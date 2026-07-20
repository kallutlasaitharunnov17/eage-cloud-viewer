"""
ChaCha20-Poly1305 AEAD (algo_id = 1).

Default recommended cipher for the STM32F767 transmitter: the F767 has a
hardware TRNG but no AES accelerator, and ChaCha20-Poly1305 is fast and
constant-time in software on Cortex-M7. 256-bit key, 96-bit nonce, 128-bit tag.
"""

from __future__ import annotations

from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
from cryptography.exceptions import InvalidTag

from ..base import AEADCipher, AEADError


class ChaCha20Poly1305Cipher(AEADCipher):
    algo_id = 1
    name = "ChaCha20-Poly1305"
    key_len = 32
    nonce_len = 12
    tag_len = 16

    def seal(self, key: bytes, nonce: bytes, plaintext: bytes, aad: bytes) -> tuple[bytes, bytes]:
        self._check_params(key, nonce)
        # cryptography returns ciphertext||tag; split off the trailing tag.
        ct_and_tag = ChaCha20Poly1305(key).encrypt(nonce, plaintext, aad)
        return ct_and_tag[: -self.tag_len], ct_and_tag[-self.tag_len :]

    def open(self, key: bytes, nonce: bytes, ciphertext: bytes, tag: bytes, aad: bytes) -> bytes:
        self._check_params(key, nonce)
        if len(tag) != self.tag_len:
            raise AEADError(f"{self.name}: tag must be {self.tag_len} bytes")
        try:
            return ChaCha20Poly1305(key).decrypt(nonce, ciphertext + tag, aad)
        except InvalidTag as exc:
            raise AEADError(f"{self.name}: authentication failed (tampered/forged/wrong key)") from exc
