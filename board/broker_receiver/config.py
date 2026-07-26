"""
Configuration for the defense HiveMQ broker image receiver.

Mirrors the STM32 defense firmware (Core/Inc/ImageTransfer.h and
Core/Src/ImageTransferThroughSIM.c), which publishes chunked JPEGs -- optionally
AES-256-GCM / ChaCha20-Poly1305 encrypted -- to a HiveMQ MQTT topic.

Unlike board/Image_decoder_with_GPS.py (which reads the same chunks off a serial
COM port via the modem's +QMTRECV framing), this package subscribes to the broker
DIRECTLY with paho-mqtt, so each MQTT payload is exactly one raw chunk body.
"""

from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
BOARD_DIR = PACKAGE_DIR.parent  # .../board  -> holds the shared image_crypto package

# ---------------------------------------------------------------------------
# HiveMQ broker  (matches firmware ImageTransferThroughSIM.c / ImageReceive.c)
# ---------------------------------------------------------------------------
MQTT_BROKER_HOST = "broker.hivemq.com"
MQTT_BROKER_PORT = 1883

# The defense firmware publishes and subscribes on "image/data"
# (ImageTransfer.h: #define MQTT_TOPIC "image/data"). Kept configurable here so a
# dedicated defense topic can be adopted later WITHOUT touching code -- just
# change this value (and the firmware's MQTT_TOPIC) to keep both ends in sync.
MQTT_TOPIC = "image/data"

MQTT_QOS = 2
MQTT_KEEPALIVE_S = 60

# ---------------------------------------------------------------------------
# Optional TLS (for a private broker on 8883). Leave disabled for the public
# broker.hivemq.com. When enabling, also set MQTT_BROKER_PORT = 8883.
# ---------------------------------------------------------------------------
USE_TLS = False
TLS_CA_CERTS = None      # path to CA bundle, or None for system defaults
TLS_CERTFILE = None      # client cert (mutual TLS), optional
TLS_KEYFILE = None       # client key  (mutual TLS), optional
MQTT_USERNAME = None
MQTT_PASSWORD = None

# ---------------------------------------------------------------------------
# Chunk protocol limits
# ---------------------------------------------------------------------------
MIN_CHUNK_BODY = 3

# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------
DEFAULT_OUTPUT_DIR = PACKAGE_DIR / "received_images"

# ---------------------------------------------------------------------------
# Decryption behaviour (same semantics as board/Image_decoder_with_GPS.py):
#   "plain"   -> always treat images as plaintext (no decryption)
#   "auto"    -> auto-detect per image: plaintext -> v1; encrypted (v2) ->
#                decrypted transparently.  (default)
#   "decrypt" -> require encryption; reject any plaintext image
# ---------------------------------------------------------------------------
DECRYPT_MODE = "auto"

# The receiver reuses the sibling board/image_crypto package (single crypto code
# path) instead of duplicating keys/algorithms.
CRYPTO_CONFIG_PATH = BOARD_DIR / "image_crypto" / "config.json"
