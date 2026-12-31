import serial
import struct
import zlib
import os
import sys
import time
from datetime import datetime

# ============================================================
# CONFIG
# ============================================================

PORT = "COM16"
BAUDRATE = 115200

DECRYPT_MODE = "auto"

# ============================================================
# CRYPTO IMPORTS
# ============================================================

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if _THIS_DIR not in sys.path:
    sys.path.insert(0, _THIS_DIR)

_CRYPTO_CONFIG_PATH = os.path.join(_THIS_DIR, "image_crypto", "config.json")

try:
    from image_crypto.envelope import V2_MAGIC
    from image_crypto.config import load_config as _load_crypto_config
    from image_crypto.keystore import KeyStore as _KeyStore
    from image_crypto.codec import decrypt_payload as _decrypt_payload
    _CRYPTO_IMPORT_OK = True
except Exception as _e:
    V2_MAGIC = b"\xE2\x5C"
    _CRYPTO_IMPORT_OK = False

_KEYSTORE = None

# ============================================================
# DB IMPORTS — save received images to ai/vision2.db
# ============================================================

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_DB_PACKAGE_ROOT = os.path.join(_REPO_ROOT, "ai", "face_dist_obj_demo_app")
if _DB_PACKAGE_ROOT not in sys.path:
    sys.path.insert(0, _DB_PACKAGE_ROOT)

try:
    from db.db import insert_received_image
    _DB_IMPORT_OK = True
except Exception as _e:
    _DB_IMPORT_OK = False

# ============================================================
# MQTT FRAMING
# ============================================================

START_MARKER = bytes.fromhex(
    "0D 0A "
    "2B 51 4D 54 52 45 43 56 3A 20 30 2C 30 2C "
    "22 69 6D 61 67 65 2F 64 61 74 61 22 2C 22"
)

END_MARKER = bytes.fromhex("22 0D 0A")

# ============================================================
# STATE
# ============================================================

STATE_HUNTING = 0
STATE_ASSEMBLING = 1

state = STATE_HUNTING
total_img_len = 0
expected_crc = 0
expected_chunk_id = 1
chunks_received = 0
img_saved = 0
img_aborted = 0

latitude = 0.0
longitude = 0.0

assembly_mode = "v1"
v2_active = False
v2_buf = bytearray()
v2_expected_id = 1
v2_total = 0

image_start_time = None
image_buffer = bytearray()

# ============================================================
# LOG
# ============================================================

def log(msg):
    ts = datetime.now().strftime("%H:%M:%S.%f")[:-3]
    print(f"[{ts}] {msg}")

# ============================================================
# SERIAL
# ============================================================

ser = serial.Serial(
    port=PORT,
    baudrate=BAUDRATE,
    timeout=0.1
)

log(f"[INIT] Listening on {PORT}")

rx_buffer = bytearray()

# ============================================================
# CRYPTO HELPERS
# ============================================================

def _decrypt_enabled():
    return DECRYPT_MODE in ("auto", "decrypt") and _CRYPTO_IMPORT_OK


def _get_keystore():
    global _KEYSTORE
    if _KEYSTORE is None:
        cfg = _load_crypto_config(_CRYPTO_CONFIG_PATH)
        _KEYSTORE = _KeyStore.from_file(cfg.keys_file)
    return _KEYSTORE

# ============================================================
# V2 (ENCRYPTED) ASSEMBLY
# ============================================================

def _v2_reset(reason=""):
    global v2_active, v2_buf, v2_expected_id, v2_total, assembly_mode
    v2_active = False
    v2_buf = bytearray()
    v2_expected_id = 1
    v2_total = 0
    assembly_mode = "v1"
    if reason:
        log(f"[V2] reset -> {reason}")


def _v2_try_total():
    global v2_total
    if v2_total:
        return
    if len(v2_buf) >= 15:
        ciphertext_len = struct.unpack(">I", v2_buf[9:13])[0]
        nonce_len = v2_buf[13]
        tag_len = v2_buf[14]
        v2_total = 15 + nonce_len + tag_len + ciphertext_len


def _v2_finalize():
    global img_aborted
    envelope = bytes(v2_buf[:v2_total])
    try:
        result = _decrypt_payload(envelope, _get_keystore())
    except Exception as e:
        log(f"[REJECT] decryption/authentication failed: {e}")
        img_aborted += 1
        return
    jpeg = result["jpeg"]
    log(f"[V2] decrypted OK  algo_id={result['algo_id']} "
        f"key_id={result['key_id']} counter={result['counter']}")
    log(f"[GPS ] Latitude : {result['latitude']:.8f}")
    log(f"[GPS ] Longitude: {result['longitude']:.8f}")
    if not (len(jpeg) >= 4 and jpeg[:2] == b"\xFF\xD8" and jpeg[-2:] == b"\xFF\xD9"):
        log("[WARN] decrypted payload missing JPEG SOI/EOI markers")
    save_image_to_db(jpeg, latitude=result["latitude"], longitude=result["longitude"])


def _process_v2(payload):
    global v2_active, v2_buf, v2_expected_id, v2_total, img_aborted
    chunk_id = payload[0]
    data = payload[3:]

    if chunk_id == 1:
        v2_buf = bytearray(data)
        v2_expected_id = 2
        v2_active = True
        v2_total = 0
        _v2_try_total()
        log(f"[V2] encrypted image start (GPS is encrypted). "
            f"have={len(v2_buf)} total={v2_total or '?'}")
    else:
        if not v2_active:
            log(f"[V2] discard chunk {chunk_id} (no active image)")
            return
        if chunk_id != v2_expected_id:
            log(f"[WARN] v2 out-of-order chunk expected={v2_expected_id} got={chunk_id}")
            img_aborted += 1
            _v2_reset("out-of-order chunk")
            return
        v2_buf.extend(data)
        v2_expected_id += 1
        if not v2_total:
            _v2_try_total()

    if v2_total and len(v2_buf) >= v2_total:
        _v2_finalize()
        _v2_reset("v2 image complete")

# ============================================================
# RESET
# ============================================================

def reset_to_hunting(reason=""):
    global state, expected_chunk_id, chunks_received, total_img_len
    global expected_crc, image_start_time, assembly_mode, image_buffer
    state = STATE_HUNTING
    expected_chunk_id = 1
    chunks_received = 0
    total_img_len = 0
    expected_crc = 0
    image_start_time = None
    assembly_mode = "v1"
    image_buffer = bytearray()
    log(f"[STATE] -> HUNTING  reason: {reason}")

# ============================================================
# SAVE TO DB
# ============================================================

def save_image_to_db(img_bytes, latitude=None, longitude=None):
    global img_saved
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    next_num = img_saved + 1
    filename = f"image_{timestamp}_{next_num:04d}.jpg"
    log(f"[DB ] Persisting {filename} ({len(img_bytes)} bytes)")
    if _DB_IMPORT_OK:
        try:
            insert_received_image(
                filename=filename,
                source="serial",
                path=None,
                data=img_bytes,
                latitude=latitude or 0.0,
                longitude=longitude or 0.0,
            )
            img_saved = next_num
            log("[DB ] Image saved to database")
        except Exception as db_err:
            log(f"[WARN] Failed to save to DB: {db_err}")
    else:
        log("[WARN] DB import unavailable; image was not persisted")
    log(
        f"[STATS] "
        f"Saved={img_saved} "
        f"Aborted={img_aborted}"
    )

# ============================================================
# PROCESS PAYLOAD
# ============================================================

def process_payload(payload):
    global state, total_img_len, expected_crc, assembly_mode
    global expected_chunk_id, chunks_received, img_aborted, image_start_time
    global latitude, longitude, image_buffer

    if len(payload) < 3:
        log("[IGNORE] payload too small")
        return

    chunk_id = payload[0]
    chunk_len = struct.unpack(">H", payload[1:3])[0]

    # v1 / v2 routing
    if chunk_id == 1:
        looks_v2 = len(payload) >= 5 and payload[3:5] == V2_MAGIC
        if _decrypt_enabled() and looks_v2:
            if assembly_mode == "v1" and state == STATE_ASSEMBLING:
                img_aborted += 1
                reset_to_hunting("new v2 image interrupted previous v1")
            assembly_mode = "v2"
        elif DECRYPT_MODE == "decrypt":
            if looks_v2 and not _CRYPTO_IMPORT_OK:
                log("[REJECT] v2 encrypted image received but image_crypto is unavailable")
                reset_to_hunting("crypto unavailable (decrypt required)")
            else:
                log("[REJECT] plaintext image received but DECRYPT_MODE='decrypt'")
                reset_to_hunting("plaintext rejected (decrypt required)")
            return
        else:
            if assembly_mode == "v2" and v2_active:
                img_aborted += 1
                _v2_reset("new v1 image interrupted previous v2")
            assembly_mode = "v1"

    if assembly_mode == "v2":
        _process_v2(payload)
        return

    # ---- v1 plaintext assembly ----

    if chunk_id == 1:
        if len(payload) < 27:
            log("[BAD] first chunk too short")
            return

        if state == STATE_ASSEMBLING:
            log("[WARN] New image started before previous image completed")
            img_aborted += 1

        total_img_len = struct.unpack(">I", payload[3:7])[0]
        expected_crc = struct.unpack(">I", payload[7:11])[0]
        latitude = struct.unpack("<d", payload[11:19])[0]
        longitude = struct.unpack("<d", payload[19:27])[0]
        image_data = payload[27:]

        image_buffer = bytearray(image_data)
        chunks_received = 1
        expected_chunk_id = 2
        image_start_time = time.time()
        state = STATE_ASSEMBLING

        log(
            f"[CHUNK] ID=1 "
            f"ChunkLen={chunk_len} "
            f"TotalImgLen={total_img_len} "
            f"CRC=0x{expected_crc:08X} "
            f"ImgBytesHere={len(image_data)}"
        )
        log(f"[GPS ] Latitude : {latitude:.8f}")
        log(f"[GPS ] Longitude: {longitude:.8f}")

        pct = (len(image_buffer) * 100) // total_img_len if total_img_len > 0 else 0
        log(
            f"[ASSEMBLE] Chunk 1 — "
            f"{len(image_buffer)} / "
            f"{total_img_len} B "
            f"({pct}%)"
        )
        if total_img_len <= 0 or len(image_buffer) < total_img_len:
            return
        # Single-chunk v1 image: fall through to completion logic below

    # ---- HUNTING MODE ----

    if state == STATE_HUNTING:
        log(
            f"[HUNT] ChunkID={chunk_id} "
            f"ChunkLen={chunk_len} "
            f"— discarding"
        )
        return

    # ---- OUT OF ORDER CHECK ----

    if chunk_id != expected_chunk_id:
        log(
            f"[WARN] Out-of-order chunk "
            f"expected={expected_chunk_id} got={chunk_id}"
        )
        img_aborted += 1
        reset_to_hunting("out-of-order chunk")
        return

    # ---- APPEND IMAGE DATA ----

    image_data = payload[3:]
    image_buffer.extend(image_data)
    chunks_received += 1
    expected_chunk_id += 1

    log(
        f"[CHUNK] ID={chunk_id} "
        f"ChunkLen={chunk_len} "
        f"ImgBytes={len(image_data)}"
    )

    pct = (len(image_buffer) * 100) // total_img_len if total_img_len > 0 else 0

    log(
        f"[ASSEMBLE] Chunk {chunks_received} — "
        f"{len(image_buffer)} / "
        f"{total_img_len} B "
        f"({pct}%)"
    )

    # ---- IMAGE COMPLETE ----

    if len(image_buffer) >= total_img_len:
        extra = len(image_buffer) - total_img_len
        if extra > 0:
            log(f"[INFO] Trimming {extra} extra bytes")

        image_bytes = bytes(image_buffer[:total_img_len])

        log(
            f"\n[ASSEMBLE] *** COMPLETE *** "
            f"{len(image_bytes)} bytes "
            f"{chunks_received} chunks"
        )

        # --- JPEG validation & CRC check ---
        start_idx = image_bytes.find(b"\xFF\xD8")
        if start_idx < 0:
            log("[ABORT] JPEG START not found")
            img_aborted += 1
            reset_to_hunting("image complete")
            return

        end_idx = image_bytes.rfind(b"\xFF\xD9")
        if end_idx < 0:
            log("[ABORT] JPEG END not found")
            img_aborted += 1
            reset_to_hunting("image complete")
            return

        jpeg_data = image_bytes[start_idx:end_idx + 2]
        log(f"[JPEG ] START={start_idx} END={end_idx}")

        calc_crc = zlib.crc32(jpeg_data) & 0xFFFFFFFF
        log(f"[CRC32] Computed : 0x{calc_crc:08X}")

        if calc_crc == expected_crc:
            log("[CRC32] MATCH - integrity verified")
        else:
            log(f"[CRC32] MISMATCH expected=0x{expected_crc:08X}")

        save_image_to_db(jpeg_data, latitude=latitude, longitude=longitude)

        if image_start_time is not None:
            rx_time = time.time() - image_start_time
            log(
                f"[TIME] Image received in "
                f"{rx_time:.3f} seconds "
                f"using {chunks_received} chunks"
            )
            image_start_time = None

        reset_to_hunting("image complete")

# ============================================================
# MAIN LOOP
# ============================================================

while True:

    data = ser.read(4096)

    if not data:
        continue

    rx_buffer.extend(data)

    while True:
        start = rx_buffer.find(START_MARKER)

        if start < 0:
            if len(rx_buffer) > 100000:
                rx_buffer.clear()
            break

        end = rx_buffer.find(END_MARKER, start + len(START_MARKER))

        if end < 0:
            break

        payload = rx_buffer[start + len(START_MARKER):end]
        process_payload(payload)

        del rx_buffer[:end + len(END_MARKER)]
