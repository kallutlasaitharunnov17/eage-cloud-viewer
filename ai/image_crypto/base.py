"""
AEAD cipher interface (the plug-and-play contract).

Any encryption algorithm plugged into this system implements AEADCipher.
Because every algorithm exposes the same seal()/open() shape and advertises
its own algo_id/key_len/nonce_len/tag_len, the rest of the system can switch
algorithms just by changing a number in config — no decode logic changes.
"""

from __future__ import annotations

from abc import ABC, abstractmethod


class AEADError(Exception):
    """Raised on authentication/decryption failure or bad parameters."""


class AEADCipher(ABC):
    """
    Authenticated Encryption with Associated Data.

    Subclasses MUST set:
        algo_id   : int   1-byte identifier stored in the envelope header
        name      : str   human-readable name
        key_len   : int   required key length in bytes
        nonce_len : int   nonce length in bytes
        tag_len   : int   authentication tag length in bytes
    """

    algo_id: int = -1
    name: str = "undefined"
    key_len: int = 0
    nonce_len: int = 0
    tag_len: int = 0

    @abstractmethod
    def seal(self, key: bytes, nonce: bytes, plaintext: bytes, aad: bytes) -> tuple[bytes, bytes]:
        """
        Encrypt plaintext.

        Returns (ciphertext, tag). ciphertext length equals plaintext length
        for the AEAD ciphers used here; tag is tag_len bytes.
        """
        raise NotImplementedError

    @abstractmethod
    def open(self, key: bytes, nonce: bytes, ciphertext: bytes, tag: bytes, aad: bytes) -> bytes:
        """
        Verify + decrypt. Returns plaintext.

        Raises AEADError if the tag does not verify (tampered/forged/wrong key).
        """
        raise NotImplementedError

    def _check_params(self, key: bytes, nonce: bytes) -> None:
        if self.key_len and len(key) != self.key_len:
            raise AEADError(f"{self.name}: key must be {self.key_len} bytes, got {len(key)}")
        if self.nonce_len and len(nonce) != self.nonce_len:
            raise AEADError(f"{self.name}: nonce must be {self.nonce_len} bytes, got {len(nonce)}")
