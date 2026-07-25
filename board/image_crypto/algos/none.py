"""
NONE "cipher" (algo_id = 0) — passthrough, NO encryption.

Purpose:
  - Represents "encryption disabled".
  - Lets the tools and tests exercise the v2 envelope machinery without crypto.

IMPORTANT: algo_id 0 provides NO confidentiality and NO authenticity. In normal
operation, "encryption disabled" means the existing plaintext (v1) pipeline is
used as-is. NONE exists only for testing/migration and must never be used to
claim a link is protected.
"""

from __future__ import annotations

from ..base import AEADCipher, AEADError


class NoneCipher(AEADCipher):
    algo_id = 0
    name = "NONE (passthrough, no encryption)"
    key_len = 0
    nonce_len = 0
    tag_len = 0

    def seal(self, key: bytes, nonce: bytes, plaintext: bytes, aad: bytes) -> tuple[bytes, bytes]:
        return bytes(plaintext), b""

    def open(self, key: bytes, nonce: bytes, ciphertext: bytes, tag: bytes, aad: bytes) -> bytes:
        if tag:
            raise AEADError("NONE cipher expects an empty tag")
        return bytes(ciphertext)
