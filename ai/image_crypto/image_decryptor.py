"""
Reference DECRYPTOR (receiver-side reference).

Takes a v2 envelope file (as produced by image_encryptor or, in future, by the
firmware transmitter) and recovers the JPEG + GPS. On authentication failure it
REJECTS (writes nothing) — the correct behaviour for a defense system.

It does NOT talk to the modem or touch the working receive pipeline
(Image_decoder_with_GPS.py is untouched). It operates on an already-reassembled
payload, which is exactly the separation of concerns requested.

Usage:
    python -m image_crypto.image_decryptor --in photo.enc --out photo_out.jpg \
        [--config config.json]
"""

from __future__ import annotations

import argparse
import sys

from .base import AEADError
from .config import load_config
from .keystore import KeyStore
from .codec import decrypt_payload
from .envelope import is_v2, EnvelopeError
from .registry import get_cipher


def _looks_like_jpeg(data: bytes) -> bool:
    return len(data) >= 4 and data[0:2] == b"\xFF\xD8" and data[-2:] == b"\xFF\xD9"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Decrypt a v2 envelope into JPEG + GPS.")
    ap.add_argument("--in", dest="infile", required=True, help="input envelope path")
    ap.add_argument("--out", dest="outfile", required=True, help="output JPEG path")
    ap.add_argument("--config", default=None, help="path to config.json")
    args = ap.parse_args(argv)

    cfg = load_config(args.config)

    with open(args.infile, "rb") as fh:
        blob = fh.read()

    # v1 vs v2 auto-detection (never breaks the existing plaintext path).
    if not is_v2(blob):
        if cfg.enabled and cfg.on_plaintext_when_enabled == "reject":
            print("[REJECT] plaintext (v1) payload but crypto is enabled (strict policy).",
                  file=sys.stderr)
            return 2
        print("[INFO] payload is not a v2 envelope; nothing to decrypt.", file=sys.stderr)
        return 3

    try:
        keystore = KeyStore.from_file(cfg.keys_file)
        result = decrypt_payload(blob, keystore)
    except (AEADError, EnvelopeError) as exc:
        print(f"[REJECT] decryption/authentication failed: {exc}", file=sys.stderr)
        return 2

    jpeg = result["jpeg"]
    cipher = get_cipher(result["algo_id"])
    print(f"[DECRYPT] algo={cipher.name} (algo_id={result['algo_id']}) "
          f"key_id={result['key_id']} counter={result['counter']}")
    print(f"[GPS] lat={result['latitude']:.8f} lon={result['longitude']:.8f}")

    if not _looks_like_jpeg(jpeg):
        print("[WARN] decrypted payload does not have JPEG SOI/EOI markers.", file=sys.stderr)

    with open(args.outfile, "wb") as fh:
        fh.write(jpeg)
    print(f"[DECRYPT] jpeg={len(jpeg)} bytes -> {args.outfile}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
