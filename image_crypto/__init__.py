"""
image_crypto — pluggable encryption/decryption layer for the image pipeline.

This package is a STANDALONE, OPT-IN crypto layer. It does NOT modify or hook
into the working transmit/receive path (firmware AT/MQTT/DMA/chunking or
Image_decoder_with_GPS.py). It provides:

  - A pluggable AEAD interface (base.AEADCipher)
  - A registry mapping a 1-byte algo_id -> cipher implementation
  - A key store (key_id -> key material)
  - A versioned "v2" envelope (pack/unpack) that carries algo_id, key_id,
    nonce, tag, counter and the ciphertext
  - Reference encryptor/decryptor tools and a round-trip self test

Enable/disable and algorithm selection are driven purely by config
(image_crypto/config.json). See ENCRYPTION_DECRYPTION.md.
"""

from .base import AEADCipher
from .registry import get_cipher, list_algorithms, ALGO_NONE, ALGO_CHACHA20_POLY1305, ALGO_AES256_GCM
from .envelope import pack_v2, unpack_v2, is_v2, V2_MAGIC, V2_HEADER_LEN
from .keystore import KeyStore
from .config import CryptoConfig, load_config

__all__ = [
    "AEADCipher",
    "get_cipher",
    "list_algorithms",
    "ALGO_NONE",
    "ALGO_CHACHA20_POLY1305",
    "ALGO_AES256_GCM",
    "pack_v2",
    "unpack_v2",
    "is_v2",
    "V2_MAGIC",
    "V2_HEADER_LEN",
    "KeyStore",
    "CryptoConfig",
    "load_config",
]
