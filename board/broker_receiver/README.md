# broker_receiver — Direct HiveMQ image receiver (defense)

Subscribe **directly** to the HiveMQ MQTT broker, reassemble the chunked JPEGs
published by the STM32 defense firmware, and — when the stream is encrypted —
**decrypt** them transparently. Each recovered image is written to
`received_images/` together with a `.json` GPS sidecar.

This is the broker-side counterpart of [`../Image_decoder_with_GPS.py`](../Image_decoder_with_GPS.py),
which reads the *same* chunk stream from a serial COM port (via the cellular
modem's `+QMTRECV` framing). Here we skip the modem/serial layer and talk to the
broker straight away, so each MQTT message payload is exactly one raw chunk body.

## Why this exists

- The firmware (`../EthernetCommOnPLBoard/Core/Src/ImageTransferThroughSIM.c`)
  publishes image chunks to a HiveMQ topic.
- On the PC side we want to pull those chunks **without** a PL board / modem in
  the loop, then decrypt exactly like the existing serial decoder.
- Crypto is **not** re-implemented here — it reuses the shared
  [`../image_crypto`](../image_crypto) package so there is a single crypto code path
  (same keys, same AES-256-GCM / ChaCha20-Poly1305 envelope).

## Wire protocol

Each MQTT payload is one chunk body. Two formats are auto-detected:

**v1 (plaintext, GPS in the clear)**

| Chunk | Layout |
|-------|--------|
| 1     | `[id:1][len:2 BE][total_len:4 BE][crc32:4 BE][lat:8 LE double][lon:8 LE double][jpeg…]` |
| N     | `[id:1][len:2 BE][jpeg…]` |

**v2 (encrypted envelope, GPS encrypted inside)**

| Chunk | Layout |
|-------|--------|
| 1     | `[id:1][len:2 BE][0xE2 0x5C envelope…]` |
| N     | `[id:1][len:2 BE][envelope…]` |

The reassembled v2 envelope is verified + decrypted by `image_crypto`; the
recovered plaintext is `lat | lon | jpeg`.

## Configuration (`config.py`)

| Setting | Default | Notes |
|---------|---------|-------|
| `MQTT_BROKER_HOST` | `broker.hivemq.com` | Public HiveMQ broker used by the firmware |
| `MQTT_BROKER_PORT` | `1883` | Use `8883` with `USE_TLS = True` for a private broker |
| `MQTT_TOPIC` | `image/data` | Matches firmware `ImageTransfer.h: MQTT_TOPIC`. Change here **and** in firmware to adopt a dedicated defense topic |
| `MQTT_QOS` | `2` | |
| `DECRYPT_MODE` | `auto` | `plain` / `auto` / `decrypt` (same semantics as the serial decoder) |
| `USE_TLS` | `False` | Enable + set certs for a private/TLS broker |

> **Topic note:** the current defense firmware publishes to `image/data` (same as
> the crop-detection project). To keep defense traffic isolated on the shared
> public broker, pick a dedicated topic (e.g. `eage/defense/image/data`) and set
> it in **both** `config.py` and the firmware's `MQTT_TOPIC`.

## Decryption keys

When `DECRYPT_MODE` is `auto` or `decrypt`, decryption uses
`../image_crypto/config.json` and its `keys_file` (`../image_crypto/keys.json`).
Create the key file if you haven't already:

```
cd ../image_crypto
cp keys.example.json keys.json   # then fill in the real hex key(s)
```

See [`../ENCRYPTION_DECRYPTION.md`](../ENCRYPTION_DECRYPTION.md) for details.
`keys.json` is git-ignored and must never be committed.

## Setup & run

```bash
# from board/broker_receiver/
python -m venv .venv
.venv\Scripts\activate            # Windows
# source .venv/bin/activate        # macOS / Linux
pip install -r requirements.txt

python mqtt_image_receiver.py
```

Handy overrides (no code changes needed):

```bash
python mqtt_image_receiver.py --topic eage/defense/image/data
python mqtt_image_receiver.py --decrypt-mode decrypt      # reject plaintext
python mqtt_image_receiver.py --decrypt-mode plain        # ignore encryption
python mqtt_image_receiver.py --output-dir D:\captures
```

Stop with `Ctrl+C`.

## Files

| File | Purpose |
|------|---------|
| `config.py` | Broker, topic, output dir and decrypt-mode settings |
| `image_decoder.py` | `ImageAssembler` — v1 (GPS) + v2 (encrypted) chunk reassembly, JPEG/CRC validation, GPS sidecar |
| `mqtt_image_receiver.py` | paho-mqtt v2 subscriber that feeds payloads to the assembler |
| `requirements.txt` | `paho-mqtt`, `cryptography` |
