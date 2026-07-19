"""
High-level encrypt/decrypt orchestration.

Ties together registry (algorithm), keystore (key) and envelope (byte layout).
Both the reference tools and any future integration should use these functions
so there is exactly ONE crypto code path.

Plaintext layout (what gets encrypted):
    lat (8 bytes, little-endian IEEE-754 double)
    lon (8 bytes, little-endian IEEE-754 double)
    JPEG bytes
This mirrors the little-endian doubles already used by the existing pipeline.
"""

from __future__ import annotations

import os
import struct

from .base import AEADError
from .registry import get_cipher, ALGO_NONE
from .keystore import KeyStore
from .envelope import build_aad, pack_v2, unpack_v2

_GPS_PREFIX_LEN = 16  # 8 (lat) + 8 (lon)


def build_plaintext(latitude: float, longitude: float, jpeg: bytes) -> bytes:
    return struct.pack("<d", float(latitude)) + struct.pack("<d", float(longitude)) + bytes(jpeg)


def split_plaintext(plaintext: bytes) -> tuple[float, float, bytes]:
    if len(plaintext) < _GPS_PREFIX_LEN:
        raise AEADError("plaintext too short to contain GPS prefix")
    latitude = struct.unpack("<d", plaintext[0:8])[0]
    longitude = struct.unpack("<d", plaintext[8:16])[0]
    jpeg = plaintext[16:]
    return latitude, longitude, jpeg


def encrypt_payload(latitude: float, longitude: float, jpeg: bytes, *,
                    algo_id: int, key_id: int, keystore: KeyStore,
                    counter: int = 0, nonce: bytes | None = None) -> bytes:
    """
    Encrypt (lat, lon, jpeg) into a complete v2 envelope byte string.

    A fresh random nonce is generated unless one is supplied (tests may pass a
    fixed nonce). NEVER reuse a (key, nonce) pair in production.
    """
    cipher = get_cipher(algo_id)
    plaintext = build_plaintext(latitude, longitude, jpeg)

    if algo_id == ALGO_NONE:
        # No confidentiality; still produce a valid (unprotected) envelope.
        return pack_v2(algo_id, key_id, counter, b"", b"", plaintext)

    key = keystore.get(key_id)
    if nonce is None:
        nonce = os.urandom(cipher.nonce_len)

    aad = build_aad(algo_id, key_id, counter, len(plaintext), nonce, cipher.tag_len)
    ciphertext, tag = cipher.seal(key, nonce, plaintext, aad)
    return pack_v2(algo_id, key_id, counter, nonce, tag, ciphertext)


def decrypt_payload(blob: bytes, keystore: KeyStore) -> dict:
    """
    Verify + decrypt a v2 envelope.

    Returns dict: latitude, longitude, jpeg, algo_id, key_id, counter.
    Raises AEADError on authentication failure (caller MUST reject the image).
    """
    fields = unpack_v2(blob)
    algo_id = fields["algo_id"]
    cipher = get_cipher(algo_id)

    if algo_id == ALGO_NONE:
        plaintext = fields["ciphertext"]
    else:
        key = keystore.get(fields["key_id"])
        plaintext = cipher.open(
            key, fields["nonce"], fields["ciphertext"], fields["tag"], fields["aad"]
        )

    latitude, longitude, jpeg = split_plaintext(plaintext)
    return {
        "latitude": latitude,
        "longitude": longitude,
        "jpeg": jpeg,
        "algo_id": algo_id,
        "key_id": fields["key_id"],
        "counter": fields["counter"],
    }
