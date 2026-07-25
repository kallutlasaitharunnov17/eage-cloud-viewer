"""
v2 encrypted envelope: byte layout only (no crypto here).

This is the reassembled logical payload format for the ENCRYPTED path. It is a
separate, self-describing "v2" format so it never collides with the existing
plaintext ("v1") chunk-1 layout used by the working pipeline. A 2-byte magic
sentinel lets a reader tell v2 from v1 without changing v1 parsing.

Layout (all multi-byte integers big-endian):

    Offset  Size            Field
    0       2               MAGIC = 0xE2 0x5C      (v2 sentinel)
    2       1               version = 0x02
    3       1               algo_id                (selects cipher via registry)
    4       1               key_id                 (selects key via keystore)
    5       4               counter (uint32)       (replay protection)
    9       4               ciphertext_len (uint32)
    13      1               nonce_len
    14      1               tag_len
    15      nonce_len       nonce
    ...     tag_len         tag
    ...     ciphertext_len  ciphertext

AAD (authenticated, not encrypted) = bytes [0 : 15 + nonce_len], i.e. the fixed
header plus the nonce. The tag therefore binds magic, version, algo_id, key_id,
counter, lengths and nonce to the ciphertext — any change is detected.

Plaintext (inside ciphertext) = lat(8, little-endian double)
                              + lon(8, little-endian double)
                              + JPEG bytes
so the geolocation is encrypted along with the image.
"""

from __future__ import annotations

import struct

V2_MAGIC = b"\xE2\x5C"
V2_VERSION = 0x02
_FIXED_PREFIX_LEN = 15  # bytes 0..14 inclusive


class EnvelopeError(Exception):
    """Raised on malformed v2 envelopes."""


def is_v2(blob: bytes) -> bool:
    """True if blob begins with the v2 magic sentinel (and version byte)."""
    return len(blob) >= 3 and blob[0:2] == V2_MAGIC and blob[2] == V2_VERSION


def build_aad(algo_id: int, key_id: int, counter: int, ciphertext_len: int,
              nonce: bytes, tag_len: int) -> bytes:
    """
    Build the associated data (everything authenticated but not encrypted).
    Must be identical on seal and open.
    """
    prefix = (
        V2_MAGIC
        + bytes([V2_VERSION, algo_id & 0xFF, key_id & 0xFF])
        + struct.pack(">I", counter & 0xFFFFFFFF)
        + struct.pack(">I", ciphertext_len & 0xFFFFFFFF)
        + bytes([len(nonce) & 0xFF, tag_len & 0xFF])
    )
    return prefix + nonce


def pack_v2(algo_id: int, key_id: int, counter: int, nonce: bytes, tag: bytes,
            ciphertext: bytes) -> bytes:
    """Assemble a complete v2 envelope byte string."""
    header = (
        V2_MAGIC
        + bytes([V2_VERSION, algo_id & 0xFF, key_id & 0xFF])
        + struct.pack(">I", counter & 0xFFFFFFFF)
        + struct.pack(">I", len(ciphertext) & 0xFFFFFFFF)
        + bytes([len(nonce) & 0xFF, len(tag) & 0xFF])
    )
    return header + nonce + tag + ciphertext


def unpack_v2(blob: bytes) -> dict:
    """
    Parse a v2 envelope into its fields (no decryption).

    Returns a dict with: algo_id, key_id, counter, nonce, tag, ciphertext, aad.
    Raises EnvelopeError if the layout is malformed.
    """
    if not is_v2(blob):
        raise EnvelopeError("not a v2 envelope (magic/version mismatch)")
    if len(blob) < _FIXED_PREFIX_LEN:
        raise EnvelopeError("truncated v2 header")

    algo_id = blob[3]
    key_id = blob[4]
    counter = struct.unpack(">I", blob[5:9])[0]
    ciphertext_len = struct.unpack(">I", blob[9:13])[0]
    nonce_len = blob[13]
    tag_len = blob[14]

    pos = _FIXED_PREFIX_LEN
    nonce_end = pos + nonce_len
    tag_end = nonce_end + tag_len
    ct_end = tag_end + ciphertext_len

    if len(blob) < ct_end:
        raise EnvelopeError(
            f"truncated v2 envelope: need {ct_end} bytes, have {len(blob)}"
        )

    nonce = blob[pos:nonce_end]
    tag = blob[nonce_end:tag_end]
    ciphertext = blob[tag_end:ct_end]
    aad = blob[:nonce_end]  # fixed prefix + nonce

    return {
        "algo_id": algo_id,
        "key_id": key_id,
        "counter": counter,
        "ciphertext_len": ciphertext_len,
        "nonce": nonce,
        "tag": tag,
        "ciphertext": ciphertext,
        "aad": aad,
    }


V2_HEADER_LEN = _FIXED_PREFIX_LEN  # fixed prefix; full header = this + nonce_len + tag_len
