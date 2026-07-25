"""
Self-contained round-trip tests for the pluggable crypto layer.

Run:
    python -m image_crypto.test_crypto_roundtrip

Covers:
  1. Encrypt -> decrypt round trip for every real algorithm (lat/lon/jpeg intact)
  2. Tamper detection (flipped ciphertext byte -> auth failure -> reject)
  3. Wrong key -> auth failure
  4. Algorithm switch by algo_id (plug-and-play)
  5. v1 vs v2 auto-detection
  6. NONE passthrough (encryption disabled semantics)
"""

from __future__ import annotations

import os
import struct
import sys

from .base import AEADError
from .keystore import KeyStore
from .codec import encrypt_payload, decrypt_payload
from .envelope import is_v2, unpack_v2
from .registry import (
    list_algorithms,
    ALGO_NONE,
    ALGO_CHACHA20_POLY1305,
    ALGO_AES256_GCM,
)

# A tiny but structurally valid JPEG (SOI ... EOI).
SAMPLE_JPEG = b"\xFF\xD8\xFF\xE0" + b"eAge-defense-test-image-payload" * 40 + b"\xFF\xD9"
LAT = 12.97160000
LON = 77.59460000

_PASS = 0
_FAIL = 0


def check(cond: bool, msg: str) -> None:
    global _PASS, _FAIL
    if cond:
        _PASS += 1
        print(f"  [PASS] {msg}")
    else:
        _FAIL += 1
        print(f"  [FAIL] {msg}")


def make_keystore() -> KeyStore:
    return KeyStore({1: os.urandom(32), 2: os.urandom(32)})


def test_roundtrip_all_algos(ks: KeyStore) -> None:
    print("[TEST] round-trip for each real algorithm")
    for algo_id in (ALGO_CHACHA20_POLY1305, ALGO_AES256_GCM):
        blob = encrypt_payload(LAT, LON, SAMPLE_JPEG, algo_id=algo_id, key_id=1,
                               keystore=ks, counter=7)
        check(is_v2(blob), f"algo {algo_id}: output is a v2 envelope")
        out = decrypt_payload(blob, ks)
        check(out["jpeg"] == SAMPLE_JPEG, f"algo {algo_id}: JPEG bytes recovered exactly")
        check(abs(out["latitude"] - LAT) < 1e-9, f"algo {algo_id}: latitude recovered")
        check(abs(out["longitude"] - LON) < 1e-9, f"algo {algo_id}: longitude recovered")
        check(out["counter"] == 7, f"algo {algo_id}: counter preserved")


def test_tamper_detection(ks: KeyStore) -> None:
    print("[TEST] tamper detection (ciphertext bit flip)")
    blob = bytearray(encrypt_payload(LAT, LON, SAMPLE_JPEG,
                                     algo_id=ALGO_CHACHA20_POLY1305, key_id=1, keystore=ks))
    blob[-1] ^= 0x01  # flip last ciphertext byte
    try:
        decrypt_payload(bytes(blob), ks)
        check(False, "tampered ciphertext should NOT decrypt")
    except AEADError:
        check(True, "tampered ciphertext rejected (auth failure)")


def test_wrong_key(ks: KeyStore) -> None:
    print("[TEST] wrong key rejection")
    blob = encrypt_payload(LAT, LON, SAMPLE_JPEG, algo_id=ALGO_AES256_GCM, key_id=1, keystore=ks)
    other = KeyStore({1: os.urandom(32)})  # different key for id 1
    try:
        decrypt_payload(blob, other)
        check(False, "wrong key should NOT decrypt")
    except AEADError:
        check(True, "wrong key rejected (auth failure)")


def test_algo_switch(ks: KeyStore) -> None:
    print("[TEST] algorithm switch is honoured by header algo_id")
    b1 = encrypt_payload(LAT, LON, SAMPLE_JPEG, algo_id=ALGO_CHACHA20_POLY1305, key_id=1, keystore=ks)
    b2 = encrypt_payload(LAT, LON, SAMPLE_JPEG, algo_id=ALGO_AES256_GCM, key_id=1, keystore=ks)
    check(unpack_v2(b1)["algo_id"] == ALGO_CHACHA20_POLY1305, "envelope 1 tags ChaCha20-Poly1305")
    check(unpack_v2(b2)["algo_id"] == ALGO_AES256_GCM, "envelope 2 tags AES-256-GCM")
    # Decryptor auto-selects the right cipher from algo_id with no code change.
    check(decrypt_payload(b1, ks)["jpeg"] == SAMPLE_JPEG, "auto-selected ChaCha decrypt OK")
    check(decrypt_payload(b2, ks)["jpeg"] == SAMPLE_JPEG, "auto-selected AES-GCM decrypt OK")


def test_v1_vs_v2_detection() -> None:
    print("[TEST] v1 vs v2 auto-detection")
    # A realistic v1 chunk-1 head: chunk_id=1, len, total_len starting with 0x00...
    v1_like = bytes([1, 0x27, 0x10]) + struct.pack(">I", 12345) + b"rest-of-plaintext"
    check(not is_v2(v1_like), "v1-style payload is NOT detected as v2")


def test_none_passthrough() -> None:
    print("[TEST] NONE passthrough (encryption disabled semantics)")
    ks = KeyStore({})
    blob = encrypt_payload(LAT, LON, SAMPLE_JPEG, algo_id=ALGO_NONE, key_id=1, keystore=ks)
    out = decrypt_payload(blob, ks)
    check(out["jpeg"] == SAMPLE_JPEG, "NONE: JPEG recovered")
    check(out["algo_id"] == ALGO_NONE, "NONE: algo_id=0 reported")


def main() -> int:
    print("Registered algorithms:")
    for a in list_algorithms():
        print(f"  algo_id={a['algo_id']:>2}  {a['name']}  "
              f"(key={a['key_len']} nonce={a['nonce_len']} tag={a['tag_len']})")
    print()

    ks = make_keystore()
    test_roundtrip_all_algos(ks)
    test_tamper_detection(ks)
    test_wrong_key(ks)
    test_algo_switch(ks)
    test_v1_vs_v2_detection()
    test_none_passthrough()

    print()
    print(f"RESULT: {_PASS} passed, {_FAIL} failed")
    return 1 if _FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
