"""
Reference ENCRYPTOR (transmitter-side reference / golden vector generator).

Takes a JPEG file + GPS coordinates and produces a v2 encrypted envelope file.
This is the reference the firmware encryptor must match byte-for-byte when the
same key/nonce/counter are used.

It does NOT talk to the modem or touch the transmit pipeline; it only produces
the encrypted logical payload (what the transmitter would later chunk).

Usage:
    python -m image_crypto.image_encryptor --in photo.jpg --out photo.enc \
        --lat 12.9716 --lon 77.5946 [--config config.json] [--counter 1]
"""

from __future__ import annotations

import argparse
import sys

from .config import load_config
from .keystore import KeyStore
from .codec import encrypt_payload
from .registry import get_cipher, ALGO_NONE


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Encrypt a JPEG + GPS into a v2 envelope.")
    ap.add_argument("--in", dest="infile", required=True, help="input JPEG path")
    ap.add_argument("--out", dest="outfile", required=True, help="output envelope path")
    ap.add_argument("--lat", type=float, required=True, help="latitude (decimal degrees)")
    ap.add_argument("--lon", type=float, required=True, help="longitude (decimal degrees)")
    ap.add_argument("--config", default=None, help="path to config.json")
    ap.add_argument("--counter", type=int, default=0, help="replay counter value")
    args = ap.parse_args(argv)

    cfg = load_config(args.config)
    if not cfg.enabled:
        print("[WARN] crypto.enabled=false in config; producing UNENCRYPTED (NONE) envelope.",
              file=sys.stderr)
        algo_id = ALGO_NONE
        keystore = KeyStore({})
    else:
        algo_id = cfg.algo_id
        keystore = KeyStore.from_file(cfg.keys_file)

    with open(args.infile, "rb") as fh:
        jpeg = fh.read()

    blob = encrypt_payload(
        args.lat, args.lon, jpeg,
        algo_id=algo_id, key_id=cfg.key_id, keystore=keystore, counter=args.counter,
    )

    with open(args.outfile, "wb") as fh:
        fh.write(blob)

    cipher = get_cipher(algo_id)
    print(f"[ENCRYPT] algo={cipher.name} (algo_id={algo_id}) key_id={cfg.key_id} "
          f"counter={args.counter}")
    print(f"[ENCRYPT] jpeg={len(jpeg)} bytes -> envelope={len(blob)} bytes -> {args.outfile}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
