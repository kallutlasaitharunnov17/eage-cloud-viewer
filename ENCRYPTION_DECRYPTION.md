# Pluggable Image Encryption / Decryption Layer

## Branch information

- **This work is on branch:** `feature/image-encryption-pluggable`
- **It is based on branch:** `Defense-StaticIP-DMA-GPS`
- **Scope:** encryption/decryption only (a new, self-contained Python package `image_crypto/`).

> **No transmission or reception of images has been disturbed.**
> The firmware transmit/receive path (`ImageTransferThroughSIM.c`, `ImageReceive.c`,
> `SMSThrougheSIM.c`, `app_netxduo.c`, modem AT/MQTT/DMA/chunking) and the existing
> PC decoder `Image_decoder_with_GPS.py` are **byte-for-byte unchanged**. This was
> verified with `git diff Defense-StaticIP-DMA-GPS` showing **no changes to any
> existing tracked file** — the only addition is the new `image_crypto/` folder.

---

## 1. What has been done (numbered)

1. **Created a new branch** `feature/image-encryption-pluggable` from
   `Defense-StaticIP-DMA-GPS` so the working baseline is untouched.

2. **Added a standalone crypto package** `image_crypto/` (new files only). It does
   NOT import from or modify the transmit/receive code. It operates on the
   *logical image payload* only, keeping crypto cleanly separated from transport.

3. **Defined a plug-and-play AEAD interface** (`image_crypto/base.py`). Every
   algorithm implements the same `seal()` / `open()` contract and advertises its
   `algo_id`, key/nonce/tag lengths.

4. **Implemented three algorithm plug-ins** (`image_crypto/algos/`):
   - `algo_id = 0` — `NONE` (passthrough, no encryption; for testing/migration)
   - `algo_id = 1` — **ChaCha20-Poly1305** (default; best fit for STM32F767, which has TRNG but no AES accelerator)
   - `algo_id = 2` — **AES-256-GCM** (for FIPS/interop needs)

5. **Built an algorithm registry** (`image_crypto/registry.py`) that maps
   `algo_id -> cipher`. Selecting/switching an algorithm is just a number or name;
   no decode logic changes. Adding a new algorithm = one new file + one registry line.

6. **Defined a versioned, self-describing "v2" envelope** (`image_crypto/envelope.py`)
   that carries `algo_id`, `key_id`, `counter` (replay protection), `nonce`, `tag`
   and the ciphertext, prefixed with a 2-byte magic sentinel `0xE2 0x5C`. The
   sentinel lets a reader distinguish encrypted (v2) payloads from the existing
   plaintext (v1) payloads **without changing v1 parsing**.

7. **Encrypted the geolocation**: the plaintext that gets encrypted is
   `lat(8) + lon(8) + JPEG`, so latitude/longitude are protected together with the
   image (today they are sent in clear).

8. **Made the AEAD tag the integrity gate**: any tampering, forgery, or wrong key
   causes authentication to fail and the image to be **rejected** (nothing saved).

9. **Added a key store** (`image_crypto/keystore.py`) mapping `key_id -> key`,
   loaded from a git-ignored `keys.json` (with a committed `keys.example.json`),
   plus a key generator (`image_crypto/gen_key.py`).

10. **Added JSON configuration** (`image_crypto/config.json` + `config.py`) — the
    single place to turn encryption on/off and choose the algorithm.
    **Committed default is `enabled: false`**, i.e. behaviour identical to today
    until explicitly enabled.

11. **Provided reference tools**:
    - `image_crypto/image_encryptor.py` — JPEG + GPS -> v2 envelope (this is the
      golden reference the firmware encryptor must match byte-for-byte).
    - `image_crypto/image_decryptor.py` — v2 envelope -> JPEG + GPS (rejects on
      auth failure; auto-detects v1 vs v2).

12. **Added a self-contained test suite** (`image_crypto/test_crypto_roundtrip.py`).
    **All 19 checks pass**: round-trip for both real algorithms, tamper detection,
    wrong-key rejection, algorithm switching, v1/v2 auto-detection, NONE passthrough.

13. **Protected secrets**: `image_crypto/.gitignore` prevents committing `keys.json`,
    `*.key`, and `*.enc` artifacts.

---

## 2. How to ENABLE / DISABLE encryption

Encryption is controlled by `image_crypto/config.json`:

```json
{
  "crypto": {
    "enabled": false,
    "algorithm": "chacha20-poly1305",
    "key_id": 1,
    "keys_file": "keys.json",
    "on_plaintext_when_enabled": "reject"
  }
}
```

- **To DISABLE (default):** set `"enabled": false`.
  The system behaves exactly like today (plaintext / v1 path). This is the shipped default.

- **To ENABLE:** set `"enabled": true` and make sure a valid `keys.json` exists
  (see section 4). Encryption is only actually "in force" when `enabled` is true
  **and** the algorithm is not `NONE`.

Programmatic check:

```python
from image_crypto.config import load_config
cfg = load_config("image_crypto/config.json")
print(cfg.enabled, cfg.active, cfg.algo_id)
```

- `on_plaintext_when_enabled`: `"reject"` (default, strict/defense — refuse a
  plaintext image while encryption is on) or `"accept"`.

> Note: for a live over-the-air link, encryption must be enabled on **both** ends
> (transmitter encrypts, receiver decrypts). The receiver auto-detects v1 vs v2
> per image via the magic sentinel, so a mismatch never produces garbage — it is
> handled by policy.

---

## 3. How to CHANGE the algorithm

Change one value in `image_crypto/config.json`:

```json
"algorithm": "chacha20-poly1305"   // or "aes-256-gcm", or "none"
```

You may use a name or the numeric `algo_id` (`0` = none, `1` = ChaCha20-Poly1305,
`2` = AES-256-GCM). The encryptor stamps the chosen `algo_id` into each envelope,
and the decryptor **auto-selects the matching algorithm from that byte** — no code
changes needed to switch.

### Adding a brand-new algorithm (e.g. an approved/indigenous cipher)

1. Create `image_crypto/algos/my_cipher.py` implementing `AEADCipher`
   (`algo_id`, `key_len`, `nonce_len`, `tag_len`, `seal()`, `open()`).
2. Register it in `image_crypto/registry.py`:
   ```python
   from .algos.my_cipher import MyCipher
   _REGISTRY[MyCipher.algo_id] = MyCipher()
   ```
3. Point `config.json` at it. Nothing else changes.

---

## 4. Key management

1. Generate a 256-bit key:
   ```
   python -m image_crypto.gen_key
   ```
2. Create `image_crypto/keys.json` (git-ignored) from `keys.example.json`:
   ```json
   { "keys": { "1": "<64-hex-chars>", "2": "<64-hex-chars>" } }
   ```
3. Select which key via `"key_id"` in `config.json`.

Keys must never be committed. For production/defense, replace the file-based store
with a hardware-backed store (secure element / HSM / STM32 OTP) — the `KeyStore`
interface stays the same.

---

## 5. How to run

Round-trip self-test (no hardware, no keys.json needed):

```
python -m image_crypto.test_crypto_roundtrip
```

Encrypt a JPEG (reference / golden vector):

```
python -m image_crypto.image_encryptor --in photo.jpg --out photo.enc \
    --lat 12.9716 --lon 77.5946 --counter 1 --config image_crypto/config.json
```

Decrypt it back:

```
python -m image_crypto.image_decryptor --in photo.enc --out photo_out.jpg \
    --config image_crypto/config.json
```

Dependency (PC decoder side only): `pip install -r image_crypto/requirements.txt`
(`cryptography`). The transmit/receive pipeline does not depend on this.

---

## 6. v2 encrypted envelope format (reference)

All multi-byte integers big-endian. This is the reassembled logical payload for
the encrypted path; transport framing/chunking is unchanged and out of scope.

```
Offset  Size            Field
0       2               MAGIC = 0xE2 0x5C   (v2 sentinel)
2       1               version = 0x02
3       1               algo_id             (registry selector)
4       1               key_id              (keystore selector)
5       4               counter (uint32)    (replay protection)
9       4               ciphertext_len (uint32)
13      1               nonce_len
14      1               tag_len
15      nonce_len       nonce
...     tag_len         tag
...     ciphertext_len  ciphertext
```

- **AAD** (authenticated, not encrypted) = bytes `[0 : 15 + nonce_len]`
  (fixed header + nonce). The tag binds all metadata to the ciphertext.
- **Plaintext** (inside ciphertext) = `lat(8, LE double) + lon(8, LE double) + JPEG`.

---

## 7. Security properties

- **Confidentiality + integrity + authenticity** via AEAD (the tag replaces CRC32
  as the security boundary; CRC32 in the existing pipeline is untouched and remains
  a transport sanity check only).
- **Geolocation encrypted** (not sent in clear).
- **Tamper/forgery/wrong-key** => authentication failure => image rejected.
- **Replay protection** via a per-image `counter` in the header (receiver policy
  can reject non-increasing counters per `key_id`).
- **Crypto agility** via `algo_id` so algorithms can be swapped or added without a
  protocol redesign.

---

## 8. Files added (all new; nothing modified)

```
image_crypto/
  __init__.py                 package exports
  base.py                     AEADCipher interface (plug-and-play contract)
  registry.py                 algo_id <-> cipher mapping
  keystore.py                 key_id -> key material
  config.py                   config loader (enable/disable, algorithm)
  config.json                 config (default: DISABLED)
  envelope.py                 v2 byte layout (pack/unpack, v1/v2 detection)
  codec.py                    high-level encrypt/decrypt orchestration
  algos/
    __init__.py
    none.py                   algo_id 0 (passthrough)
    chacha20poly1305.py       algo_id 1 (default)
    aes256gcm.py              algo_id 2
  image_encryptor.py          reference encryptor CLI (golden vectors)
  image_decryptor.py          reference decryptor CLI (rejects on auth fail)
  test_crypto_roundtrip.py    self-test (19 checks, all passing)
  gen_key.py                  256-bit key generator
  keys.example.json           key file template (copy to keys.json)
  requirements.txt            cryptography dependency (PC side only)
  .gitignore                  keeps keys.json / *.enc out of git
ENCRYPTION_DECRYPTION.md      this document
```

---

## 9. What is intentionally NOT included (next steps)

- **Firmware-side encryptor** (STM32F767, e.g. via mbedTLS ChaCha20-Poly1305) that
  produces the identical v2 envelope before chunking. The Python reference encryptor
  here is the golden vector for that work.
- **Integrating decryption into the live `Image_decoder_with_GPS.py`**. It was left
  untouched on purpose (per the requirement not to disturb reception). When desired,
  a single additive hook after reassembly can call `image_crypto.codec.decrypt_payload`
  for v2 payloads while leaving the v1 path exactly as-is.
