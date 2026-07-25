"""
Crypto configuration loader (JSON, no third-party deps).

This is the single place that answers the two operator questions:
  1. Is encryption enabled?           -> config "enabled"
  2. Which algorithm is used?          -> config "algorithm" (name or algo_id)

See image_crypto/config.json (committed default = DISABLED, so behaviour is
identical to today until you explicitly turn it on).
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass

from .registry import resolve_algo_id, ALGO_NONE

_DEFAULT_CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.json")


@dataclass
class CryptoConfig:
    enabled: bool = False
    algo_id: int = ALGO_NONE
    key_id: int = 1
    keys_file: str = "keys.json"
    # Policy: when encryption is enabled but a PLAINTEXT (v1) image arrives.
    #   "reject" (default, strict/defense) or "accept".
    on_plaintext_when_enabled: str = "reject"

    @property
    def active(self) -> bool:
        """Encryption is actually in force only if enabled AND a real cipher."""
        return bool(self.enabled) and self.algo_id != ALGO_NONE


def load_config(path: str | None = None) -> CryptoConfig:
    cfg_path = path or _DEFAULT_CONFIG_PATH
    if not os.path.exists(cfg_path):
        # Missing config = safe default (disabled), matching today's behaviour.
        return CryptoConfig()

    with open(cfg_path, "r", encoding="utf-8") as fh:
        raw = json.load(fh)

    crypto = raw.get("crypto", raw)  # allow either {"crypto": {...}} or flat
    algo_value = crypto.get("algorithm", crypto.get("algo_id", ALGO_NONE))
    algo_id = resolve_algo_id(algo_value)

    # Resolve keys_file relative to the config file's directory if not absolute.
    keys_file = str(crypto.get("keys_file", "keys.json"))
    if not os.path.isabs(keys_file):
        keys_file = os.path.join(os.path.dirname(cfg_path), keys_file)

    return CryptoConfig(
        enabled=bool(crypto.get("enabled", False)),
        algo_id=algo_id,
        key_id=int(crypto.get("key_id", 1)),
        keys_file=keys_file,
        on_plaintext_when_enabled=str(crypto.get("on_plaintext_when_enabled", "reject")).lower(),
    )
