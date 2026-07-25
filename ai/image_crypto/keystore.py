"""
Key store: maps key_id -> raw key bytes.

Keys are loaded from a JSON file that is NEVER committed (see .gitignore). A
committed example (keys.example.json) shows the format. Keys are hex-encoded.

For production/defense this should be replaced by a hardware-backed store
(secure element / HSM / STM32 OTP). The interface stays the same.
"""

from __future__ import annotations

import json
import os


class KeyStoreError(Exception):
    pass


class KeyStore:
    def __init__(self, keys: dict[int, bytes]):
        self._keys = dict(keys)

    @classmethod
    def from_file(cls, path: str) -> "KeyStore":
        if not os.path.exists(path):
            raise KeyStoreError(
                f"Key file not found: {path}. Copy keys.example.json to keys.json "
                f"and fill in real keys (see ENCRYPTION_DECRYPTION.md)."
            )
        with open(path, "r", encoding="utf-8") as fh:
            raw = json.load(fh)

        keys: dict[int, bytes] = {}
        for k, v in (raw.get("keys") or {}).items():
            try:
                key_id = int(k)
            except ValueError as exc:
                raise KeyStoreError(f"key_id must be an integer, got '{k}'") from exc
            key_bytes = bytes.fromhex(str(v).strip())
            keys[key_id] = key_bytes

        if not keys:
            raise KeyStoreError(f"No keys found in {path}")
        return cls(keys)

    def get(self, key_id: int) -> bytes:
        if key_id not in self._keys:
            raise KeyStoreError(
                f"key_id={key_id} not present in key store. Available: {sorted(self._keys)}"
            )
        return self._keys[key_id]

    def key_ids(self) -> list[int]:
        return sorted(self._keys)
