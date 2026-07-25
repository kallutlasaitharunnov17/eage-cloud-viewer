# Pluggable Image Encryption / Decryption Layer

## Quickstart (TL;DR)

**Default behaviour is unchanged** — encryption is OFF by default and the current
plaintext transmit/receive keeps working as-is.

**PC decoder (Sai):**
1. `pip install -r image_crypto/requirements.txt`
2. `python -m image_crypto.test_crypto_roundtrip`  → expect "19 passed, 0 failed"
3. Leave `DECRYPT_MODE = "auto"` in `Image_decoder_with_GPS.py` (plaintext still works).
4. To decrypt: copy `image_crypto/keys.example.json` → `image_crypto/keys.json`,
   put the shared key under id `"1"` (make one with `python -m image_crypto.gen_key`),
   then run the decoder as usual.

**Firmware (Ajay):**
1. Default build = plaintext, unchanged. Do nothing to keep today's behaviour.
2. To enable encryption: `crypto_config.h` → `#define CRYPTO_ENABLED 1`.
3. Set `CRYPTO_KEY_BYTES` in `image_crypto.c` to match the PC `keys.json` (same `key_id`).
4. Enable the RNG peripheral in CubeMX (`MX_RNG_Init`), rebuild, flash.

**Switches:** enable/disable = `DECRYPT_MODE` (PC) / `CRYPTO_ENABLED` (firmware);
change algorithm = `image_crypto/config.json` (PC) / `CRYPTO_ALGO_ID` (firmware).

---

## Branch information

- **This work is on branch:** `feature/image-encryption-pluggable`
- **It is based on branch:** `Defense-StaticIP-DMA-GPS`
- **Scope:** encryption/decryption only (a new, self-contained Python package `image_crypto/`).

> **The working plaintext transmit/receive behaviour is preserved.**
> On-board encryption is added **behind a compile flag `CRYPTO_ENABLED` that
> defaults to `0` (OFF)**. With the flag off, the firmware builds and behaves
> **exactly** as the working plaintext pipeline — the modem/AT/MQTT/DMA code is
> untouched and every addition in `ImageTransferThroughSIM.c` is inside
> `#if CRYPTO_ENABLED` guards.
>
> The PC decoder `Image_decoder_with_GPS.py` was changed **additively only**: a
> configurable `DECRYPT_MODE` (`plain` / `auto` / `decrypt`, default `auto`) selects
> behaviour. In `plain` mode, or for any non-encrypted image, the original v1
> decoding path runs unchanged; encrypted (v2) images are decrypted transparently.
> No modem/serial/framing logic was altered.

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

14. **Implemented ON-BOARD (firmware) encryption (Option A — compile flag, default
    OFF)**: a self-contained RFC 8439 ChaCha20-Poly1305 in C plus a v2 envelope
    builder, wired into the transmitter behind `#if CRYPTO_ENABLED`. Default build
    is unchanged (plaintext). Compiles clean for Cortex-M7 and carries an on-board
    RFC known-answer self-test. See section 9.

15. **Added AES-256-GCM on the firmware too** (`aes_gcm.c/.h`, software AES + GCM
    with a NIST known-answer self-test). `image_crypto.c` now dispatches to the
    algorithm chosen by `CRYPTO_ALGO_ID` (ChaCha20-Poly1305 or AES-256-GCM) through
    a uniform interface; the v2 envelope and PC decoder are unchanged. Both firmware
    ciphers compile clean for Cortex-M7 and their KAT vectors were verified against
    the audited Python library.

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

## 8. Files added — `image_crypto/` package (all new)

(The firmware files and the modified files are listed separately in sections 9 and 10.)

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

## 9. On-board (firmware) encryption — STM32F767

On-board encryption is implemented as **Option A: a compile flag, default OFF**.
When enabled, the transmitter encrypts `lat + lon + JPEG` into the same v2 envelope
described above and streams it over the existing modem/AT/MQTT path. When disabled
(default) the firmware is identical to today.

### Firmware files added
```
EthernetCommOnPLBoard/Core/Inc/crypto_config.h        compile-time switches (default OFF)
EthernetCommOnPLBoard/Core/Inc/chacha20poly1305.h     self-contained AEAD (no HAL deps)
EthernetCommOnPLBoard/Core/Src/chacha20poly1305.c     RFC 8439 ChaCha20-Poly1305 + RFC KAT self-test
EthernetCommOnPLBoard/Core/Inc/aes_gcm.h              self-contained AES-256-GCM (no HAL deps)
EthernetCommOnPLBoard/Core/Src/aes_gcm.c              AES-256 + GCM + NIST KAT self-test
EthernetCommOnPLBoard/Core/Inc/image_crypto.h         v2 envelope builder API
EthernetCommOnPLBoard/Core/Src/image_crypto.c         builds envelope (dispatches by algo), in-place encryption, nonce, key
```
One existing file is touched, **only inside `#if CRYPTO_ENABLED` guards**:
`EthernetCommOnPLBoard/Core/Src/ImageTransferThroughSIM.c` (adds a guarded
`publish_image_data_encrypted()` and a guarded early dispatch in
`publish_image_data()`; the plaintext code path is unchanged).

### Enable / disable on the board
Edit `EthernetCommOnPLBoard/Core/Inc/crypto_config.h`:
- **Disable (default):** `#define CRYPTO_ENABLED 0`  → identical to today.
- **Enable:** `#define CRYPTO_ENABLED 1` and rebuild/flash.

### Change the algorithm on the board
Both AEAD algorithms are now implemented in firmware. Set one line in
`crypto_config.h`:
- `#define CRYPTO_ALGO_ID CRYPTO_ALGO_CHACHA20_POLY1305` (value 1, default)
- `#define CRYPTO_ALGO_ID CRYPTO_ALGO_AES256_GCM`       (value 2)

`image_crypto.c` dispatches to the selected provider via a uniform interface;
both use a 12-byte nonce and 16-byte tag and the same v2 envelope, so only the
`algo_id` byte changes on the wire and the PC decryptor auto-selects the matching
cipher. No protocol change.

### Key and nonce (required for real security)
- **Key:** set the 32-byte `CRYPTO_KEY_BYTES` in `image_crypto.c` to match the PC
  `keys.json` entry for the same `CRYPTO_KEY_ID`. For production/defense, load it
  from secure storage (STM32 OTP / secure element), not a flash constant.
- **Nonce:** `CRYPTO_USE_HAL_RNG 1` (default) uses the STM32 hardware TRNG — you
  must enable the RNG peripheral (CubeMX `MX_RNG_Init`, provide `hrng`). A unique
  nonce per image is mandatory; never reuse a (key, nonce) pair.

### Performance / link stability (AES-256-GCM)
Software AES-256-GCM is CPU-heavy on the F767 (no AES accelerator). A naive
implementation encrypting a whole image in one burst starved the modem/keep-alive
thread and dropped the cellular link (`+QIURC: "pdpdeact"` / `+QMTSTAT`). Two
mitigations are in place:
- **Faster cipher:** `aes_gcm.c` uses `xtime`-based MixColumns and a **4-bit-table
  GHASH** (Shoup) instead of a bit-by-bit GF(2^128) multiply — roughly 5-10x
  faster, so the per-image CPU time is much smaller.
- **RTOS yield:** `image_crypto.c` encrypts the image in `CRYPTO_YIELD_SEGMENT_BYTES`
  segments (default 8192) and calls `image_crypto_yield()` between them; the
  firmware override calls `tx_thread_relinquish()` so the network/keep-alive
  thread keeps the link alive during encryption. ChaCha20-Poly1305 is light and
  unaffected. The optimized AES-GCM was validated against the NIST vector and the
  table GHASH cross-checked against a bit-by-bit reference.

### Correctness / verification
- Both `chacha20poly1305.c` and `aes_gcm.c` compile cleanly for Cortex-M7
  (`-Wall -Wextra`, STM32CubeIDE toolchain), and `image_crypto.c` compiles for
  both `CRYPTO_ALGO_ID` selections.
- `chacha20poly1305.c` embeds the **official RFC 8439 §2.8.2 known-answer test**;
  `aes_gcm.c` embeds a **NIST AES-256-GCM known-answer test**. Each self-test
  checks encrypt, streaming split, decrypt round-trip and tamper-detection. With
  `CRYPTO_RUN_SELFTEST 1` (default) the board **refuses to encrypt** if the
  self-test for the selected algorithm fails.
- Both embedded KAT vectors were cross-checked against the audited Python
  `cryptography` library, and the envelope byte layout matches `image_crypto/`
  (which has 19 passing tests). So a board that passes the self-test produces
  envelopes the PC `image_crypto` decryptor can verify and decrypt — for either
  algorithm.

## 10. Receiver decoding — `Image_decoder_with_GPS.py`

The live PC decoder now supports both plaintext and encrypted images. The change
is **additive**: the plaintext (v1) code path is unchanged and is used whenever an
image is not encrypted.

### Configure the receiver
Set `DECRYPT_MODE` near the top of `Image_decoder_with_GPS.py`:

- `"plain"`   — always treat images as plaintext (original behaviour, no decryption).
- `"auto"`    — **(default)** auto-detect per image: plaintext decodes as before;
  encrypted (v2) images are decrypted transparently.
- `"decrypt"` — require encryption; reject any plaintext image (strict/defense).

Detection is by the v2 magic sentinel `0xE2 0x5C`, so a normal plaintext image
(whose first-chunk bytes are an image length) is never misread as encrypted.

### Keys on the receiver
Decryption uses `image_crypto/keys.json` (via `image_crypto/config.json`
`keys_file`/`key_id`). The `key_id` for a given image is read from the envelope,
and the matching key must exist in `keys.json`. On authentication failure the
image is **rejected** (nothing saved) — required behaviour for defense.

### Verified
An automated test drove the real `process_payload()` with a firmware-format v2
envelope and confirmed: encrypted image decrypts (GPS + JPEG byte-exact) and is
saved, a tampered envelope is rejected, and a plaintext image still uses the
original v1 path. The firmware envelope bytes are identical to the PC
`image_crypto.encrypt_payload` output, so board and PC are interoperable.
