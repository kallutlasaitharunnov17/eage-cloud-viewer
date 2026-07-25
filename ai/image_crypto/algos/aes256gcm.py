"""
AES-256-GCM AEAD (algo_id = 2).

Alternative for FIPS/interop mandates. Software AES is fine on a Cortex-M7;
if the transmitter MCU is later changed to one with a CRYP hardware block, the
firmware provider can be swapped to hardware AES with no protocol change.
256-bit key, 96-bit nonce, 128-bit tag.
"""

from __future__ import annotations

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidTag

from ..base import AEADCipher, AEADError


class AES256GCMCipher(AEADCipher):
    algo_id = 2
    name = "AES-256-GCM"
    key_len = 32
    nonce_len = 12
    tag_len = 16

    def seal(self, key: bytes, nonce: bytes, plaintext: bytes, aad: bytes) -> tuple[bytes, bytes]:
        self._check_params(key, nonce)
        ct_and_tag = AESGCM(key).encrypt(nonce, plaintext, aad)
        return ct_and_tag[: -self.tag_len], ct_and_tag[-self.tag_len :]

    def open(self, key: bytes, nonce: bytes, ciphertext: bytes, tag: bytes, aad: bytes) -> bytes:
        self._check_params(key, nonce)
        if len(tag) != self.tag_len:
            raise AEADError(f"{self.name}: tag must be {self.tag_len} bytes")
        try:
            return AESGCM(key).decrypt(nonce, ciphertext + tag, aad)
        except InvalidTag as exc:
            raise AEADError(f"{self.name}: authentication failed (tampered/forged/wrong key)") from exc
