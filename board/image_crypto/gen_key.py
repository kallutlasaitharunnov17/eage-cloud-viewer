"""
Generate a random 256-bit key (hex) for use in keys.json.

Usage:
    python -m image_crypto.gen_key
"""

import os


def main() -> None:
    print(os.urandom(32).hex())


if __name__ == "__main__":
    main()
