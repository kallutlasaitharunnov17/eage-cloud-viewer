"""
Algorithm registry: maps a 1-byte algo_id -> AEADCipher instance.

This is the plug-and-play core. To add a new algorithm:
  1. Create image_crypto/algos/<name>.py implementing AEADCipher.
  2. Import it here and add it to _REGISTRY.
Nothing else in the decode/encode flow needs to change; selection is by algo_id.
"""

from __future__ import annotations

from .base import AEADCipher
from .algos.none import NoneCipher
from .algos.chacha20poly1305 import ChaCha20Poly1305Cipher
from .algos.aes256gcm import AES256GCMCipher

# Public algo_id constants
ALGO_NONE = 0
ALGO_CHACHA20_POLY1305 = 1
ALGO_AES256_GCM = 2

_REGISTRY: dict[int, AEADCipher] = {
    ALGO_NONE: NoneCipher(),
    ALGO_CHACHA20_POLY1305: ChaCha20Poly1305Cipher(),
    ALGO_AES256_GCM: AES256GCMCipher(),
}

# Convenience: name -> algo_id (for config that uses names instead of numbers)
_NAME_TO_ID: dict[str, int] = {
    "none": ALGO_NONE,
    "chacha20-poly1305": ALGO_CHACHA20_POLY1305,
    "chacha20poly1305": ALGO_CHACHA20_POLY1305,
    "aes-256-gcm": ALGO_AES256_GCM,
    "aes256gcm": ALGO_AES256_GCM,
    "aes256-gcm": ALGO_AES256_GCM,
}


def get_cipher(algo_id: int) -> AEADCipher:
    """Return the cipher implementation for algo_id, or raise KeyError."""
    if algo_id not in _REGISTRY:
        raise KeyError(f"Unknown algo_id={algo_id}. Registered: {sorted(_REGISTRY)}")
    return _REGISTRY[algo_id]


def resolve_algo_id(value) -> int:
    """Accept an int algo_id or a case-insensitive algorithm name -> algo_id."""
    if isinstance(value, int) and not isinstance(value, bool):
        if value not in _REGISTRY:
            raise KeyError(f"Unknown algo_id={value}. Registered: {sorted(_REGISTRY)}")
        return value
    key = str(value).strip().lower()
    if key not in _NAME_TO_ID:
        raise KeyError(f"Unknown algorithm name '{value}'. Known: {sorted(_NAME_TO_ID)}")
    return _NAME_TO_ID[key]


def list_algorithms() -> list[dict]:
    """Return metadata for all registered algorithms (for logging/CLI)."""
    out = []
    for algo_id, cipher in sorted(_REGISTRY.items()):
        out.append(
            {
                "algo_id": algo_id,
                "name": cipher.name,
                "key_len": cipher.key_len,
                "nonce_len": cipher.nonce_len,
                "tag_len": cipher.tag_len,
            }
        )
    return out
