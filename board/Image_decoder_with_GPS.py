import serial
import struct
import zlib
import os
import json
import time
import cv2
import numpy as np
from datetime import datetime

# ============================================================
# CONFIG
# ============================================================

PORT = "COM6"
BAUDRATE = 115200

SAVE_DIR = None
FAILED_DIR = None

# MQTT framing
START_MARKER = bytes.fromhex(
    "0D 0A "
    "2B 51 4D 54 52 45 43 56 3A 20 30 2C 30 2C "
    "22 69 6D 61 67 65 2F 64 61 74 61 22 2C 22"
)

END_MARKER = bytes.fromhex("22 0D 0A")

# ============================================================
# ENCRYPTION / DECRYPTION (optional, additive — does not change plaintext path)
# ============================================================
# How to handle received images:
#   "plain"   -> always treat as plaintext (ORIGINAL behavior, no decryption)
#   "auto"    -> auto-detect per image: plaintext decodes as before; encrypted
#                (v2) images are decrypted transparently. (default)
#   "decrypt" -> require encryption; reject any plaintext image
DECRYPT_MODE = "auto"

import sys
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
    _CRYPTO_IMPORT_ERR = ""
except Exception as _e:  # keep the decoder usable even if crypto libs are absent
    V2_MAGIC = b"\xE2\x5C"
    _CRYPTO_IMPORT_OK = False
    _CRYPTO_IMPORT_ERR = str(_e)

_KEYSTORE = None

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_PIPELINES_ROOT = os.path.join(_REPO_ROOT, "ai", "face_dist_obj_demo_app")
if _PIPELINES_ROOT not in sys.path:
    sys.path.insert(0, _PIPELINES_ROOT)

try:
    from pipelines.object_detection.scene_change import detect_scene_changes
    _SCENE_CHANGE_IMPORT_OK = True
    _SCENE_CHANGE_IMPORT_ERR = ""
except Exception as _e:
    _SCENE_CHANGE_IMPORT_OK = False
    _SCENE_CHANGE_IMPORT_ERR = str(_e)

try:
    from pipelines.infrared_detection import run_infrared_detection
    _INFRARED_IMPORT_OK = True
    _INFRARED_IMPORT_ERR = ""
except Exception as _e:
    _INFRARED_IMPORT_OK = False
    _INFRARED_IMPORT_ERR = str(_e)

# ---------------------------------------------------------------------------
# DB support — save received images to the DB instead of filesystem
# ---------------------------------------------------------------------------
_DB_IMPORT_OK = False
_DB_IMPORT_ERR = ""
try:
    _DB_PATH = os.path.join(_PIPELINES_ROOT, "db", "db.py")
    if _PIPELINES_ROOT not in sys.path:
        sys.path.insert(0, _PIPELINES_ROOT)
    from db.db import insert_received_image, insert_result_log
    _DB_IMPORT_OK = True
except Exception as _e:
    _DB_IMPORT_OK = False
    _DB_IMPORT_ERR = str(_e)

# ============================================================
# REFERENCE IMAGE CONFIG
# ============================================================

REFERENCE_DIR = os.path.join(_REPO_ROOT, "reference_images")

os.makedirs(REFERENCE_DIR, exist_ok=True)


def _decrypt_enabled():
    return DECRYPT_MODE in ("auto", "decrypt") and _CRYPTO_IMPORT_OK


def _get_keystore():
    global _KEYSTORE
    if _KEYSTORE is None:
        cfg = _load_crypto_config(_CRYPTO_CONFIG_PATH)
        _KEYSTORE = _KeyStore.from_file(cfg.keys_file)
    return _KEYSTORE


# ============================================================
# REFERENCE IMAGE MANAGEMENT
# ============================================================

def get_reference_image_path(filename):
    return os.path.join(REFERENCE_DIR, filename)


def save_reference_image(image_bytes, filename=None):
    if filename is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        filename = f"reference_{timestamp}.jpg"
    filepath = get_reference_image_path(filename)
    with open(filepath, "wb") as f:
        f.write(image_bytes)
    log(f"[REFERENCE] Saved: {filepath}")
    return filepath


def load_reference_image(filename):
    filepath = get_reference_image_path(filename)
    if not os.path.exists(filepath):
        log(f"[REFERENCE] File not found: {filepath}")
        return None
    with open(filepath, "rb") as f:
        image_bytes = f.read()
    image_array = np.frombuffer(image_bytes, dtype=np.uint8)
    image = cv2.imdecode(image_array, cv2.IMREAD_COLOR)
    if image is None:
        log(f"[REFERENCE] Failed to decode: {filepath}")
        return None
    log(f"[REFERENCE] Loaded: {filepath}")
    return image


def list_reference_images():
    if not os.path.isdir(REFERENCE_DIR):
        return []
    return sorted([
        f for f in os.listdir(REFERENCE_DIR)
        if f.lower().endswith((".jpg", ".jpeg", ".png", ".bmp", ".tiff"))
    ])


def clear_reference_image(filename):
    filepath = get_reference_image_path(filename)
    if os.path.exists(filepath):
        os.remove(filepath)
        log(f"[REFERENCE] Cleared: {filepath}")
        return True
    return False


def clear_all_reference_images():
    if not os.path.isdir(REFERENCE_DIR):
        return 0
    count = 0
    for fname in os.listdir(REFERENCE_DIR):
        fpath = os.path.join(REFERENCE_DIR, fname)
        if os.path.isfile(fpath):
            os.remove(fpath)
            count += 1
    log(f"[REFERENCE] Cleared {count} reference images")
    return count


def has_reference_image():
    return len(list_reference_images()) > 0


def get_latest_reference_image():
    images = list_reference_images()
    if not images:
        return None, None
    latest = images[-1]
    image = load_reference_image(latest)
    return latest, image


try:
    import streamlit as st
    _STREAMLIT_IMPORT_OK = True
except Exception:
    _STREAMLIT_IMPORT_OK = False


def render_reference_sidebar():
    if not _STREAMLIT_IMPORT_OK:
        return None, False

    st.sidebar.title("Reference Image")

    ref_images = list_reference_images()

    with st.sidebar:
        st.markdown("### Set Reference Image")

        selected = st.selectbox(
            "Choose reference image",
            [""] + ref_images,
            index=0,
        )

        col1, col2 = st.columns(2)

        with col1:
            if st.button("Set Reference", use_container_width=True):
                if selected:
                    st.session_state["reference_image"] = selected
                    st.session_state["reference_set"] = True
                    st.sidebar.success(f"Reference set: {selected}")
                else:
                    st.sidebar.warning("Select a reference image first")

        with col2:
            if st.button("Clear Reference", use_container_width=True):
                st.session_state["reference_image"] = None
                st.session_state["reference_set"] = False
                st.sidebar.info("Reference cleared")

        st.markdown("---")
        st.markdown("### Reference Management")

        if st.button("List Reference Images", use_container_width=True):
            if ref_images:
                for img in ref_images:
                    st.sidebar.text(img)
            else:
                st.sidebar.info("No reference images found")

        if st.button("Clear All References", use_container_width=True):
            clear_all_reference_images()
            st.sidebar.warning("All reference images cleared")

        uploaded = st.file_uploader(
            "Choose an image",
            type=["jpg", "jpeg", "png", "bmp"],
            key="ref_upload",
        )
        if uploaded is not None:
            save_reference_image(uploaded.read())
            st.sidebar.success("Reference image saved")

    reference_filename = st.session_state.get("reference_image")
    reference_set = st.session_state.get("reference_set", False)

    return reference_filename, reference_set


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

image_start_time = None
max_image_size = 0

image_buffer = bytearray()
modem_buffer = bytearray()

debug_file = None
debug_filename = None

received_chunks = []

latitude = 0.0
longitude = 0.0

# v2 (encrypted) assembly state — independent of the v1 plaintext state above
assembly_mode = "v1"      # "v1" = plaintext, "v2" = encrypted envelope
v2_active = False
v2_buf = bytearray()
v2_expected_id = 1
v2_total = 0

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
# HUNTING
# ============================================================

def reset_to_hunting(reason=""):

    global state
    global expected_chunk_id
    global chunks_received
    global image_buffer
    global total_img_len
    global expected_crc

    global debug_file
    global debug_filename

    if debug_file:

        debug_file.close()
        debug_file = None

        if reason != "image complete":
            log(
                f"[DEBUG] Incomplete image data saved:\n"
                f"        {debug_filename}"
            )

    debug_filename = None

    state = STATE_HUNTING
    expected_chunk_id = 1
    chunks_received = 0
    total_img_len = 0
    expected_crc = 0
    image_buffer = bytearray()

    log(f"[STATE] -> HUNTING  reason: {reason}")

# ============================================================
# SAVE IMAGE
# ============================================================

def save_image(img_bytes, latitude=None, longitude=None):

    global img_saved
    global max_image_size

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    img_saved += 1
    filename = f"image_{timestamp}_{img_saved:04d}.jpg"

    log(f"[DB] Persisting image {filename} to database")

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
            log("[DB] Image saved to database")
        except Exception as db_err:
            log(f"[WARN] Failed to save to DB: {db_err}")
            return

    if len(img_bytes) > max_image_size:
        max_image_size = len(img_bytes)

    log(
    f"[STATS] "
    f"Saved={img_saved} "
    f"Aborted={img_aborted} "
    f"MaxImage={max_image_size} bytes"
    )

# ============================================================
# JPEG VALIDATOR
# ============================================================

def decode_and_save_jpeg(image_bytes, expected_crc):

    global img_aborted

    start_idx = image_bytes.find(b"\xFF\xD8")

    if start_idx < 0:
        log("[ABORT] JPEG START not found")
        img_aborted += 1
        return

    end_idx = image_bytes.rfind(b"\xFF\xD9")

    if end_idx < 0:
        log("[ABORT] JPEG END not found")
        img_aborted += 1
        return

    jpeg_data = image_bytes[
        start_idx:end_idx + 2
    ]

    log(
        f"[JPEG ] START={start_idx} "
        f"END={end_idx}"
    )

    calc_crc = (
        zlib.crc32(jpeg_data)
        & 0xFFFFFFFF
    )

    log(
        f"[CRC32] Computed : "
        f"0x{calc_crc:08X}"
    )

    if calc_crc == expected_crc:
        log(
            "[CRC32] MATCH - integrity verified"
        )
    else:
        log(
            f"[CRC32] MISMATCH "
            f"expected=0x{expected_crc:08X}"
        )

    save_image(jpeg_data, latitude=latitude, longitude=longitude)
    global debug_file
    global debug_filename

    if debug_file:
        debug_file.close()
        debug_file = None

    if debug_filename and os.path.exists(debug_filename):
        os.remove(debug_filename)
        log("[DEBUG] Temporary image data deleted")

    debug_filename = None

# ============================================================
# V2 (ENCRYPTED) ASSEMBLY — used only for encrypted images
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
    """Compute total envelope size once the 15-byte fixed header is available."""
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
    save_image(jpeg, latitude=result["latitude"], longitude=result["longitude"])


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
# PROCESS MQTT PAYLOAD
# ============================================================
def process_payload(payload):

    global state
    global total_img_len
    global expected_crc
    global image_buffer
    global expected_chunk_id
    global chunks_received
    global img_aborted
    global image_start_time
    global received_chunks
    global debug_file
    global debug_filename
    global latitude
    global longitude
    global assembly_mode

    if len(payload) < 3:
        log("[IGNORE] payload too small")
        return

    chunk_id = payload[0]

    chunk_len = struct.unpack(
        ">H",
        payload[1:3]
    )[0]

    # ========================================================
    # v1 / v2 ROUTING (encryption support; plaintext path unchanged)
    # ========================================================
    if chunk_id == 1:
        looks_v2 = len(payload) >= 5 and payload[3:5] == V2_MAGIC
        if _decrypt_enabled() and looks_v2:
            assembly_mode = "v2"
        elif DECRYPT_MODE == "decrypt":
            log("[REJECT] plaintext image received but DECRYPT_MODE='decrypt'")
            reset_to_hunting("plaintext rejected (decrypt required)")
            return
        else:
            assembly_mode = "v1"

    if assembly_mode == "v2":
        _process_v2(payload)
        return

    # ========================================================
    # DEBUG RECORDING (Record EVERYTHING received)
    # ========================================================

    received_chunks.append(chunk_id)

    if debug_file:

        debug_file.write(
            b"\n=====================================\n"
        )

        debug_file.write(
            f"Chunk ID     : {chunk_id}\n".encode()
        )

        debug_file.write(
            f"Chunk Length : {chunk_len}\n".encode()
        )

        debug_file.write(
            f"Payload Size : {len(payload)}\n".encode()
        )

        debug_file.write(
            b"-------------------------------------\n"
        )

        # Store COMPLETE payload
        debug_file.write(payload)

        debug_file.write(
            b"\n=====================================\n"
        )

        debug_file.flush()

    # ========================================================
    # FIRST CHUNK
    # ========================================================

    if chunk_id == 1:

        image_start_time = time.time()

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        debug_filename = os.path.join(
            FAILED_DIR,
            f"image_{timestamp}.txt"
        )

        debug_file = open(debug_filename, "wb")

        received_chunks = []


        if len(payload) < 27:
            log("[BAD] first chunk too short")
            return

        if state == STATE_ASSEMBLING:

            log(
                "[WARN] New image started before "
                "previous image completed"
            )

            img_aborted += 1

        total_img_len = struct.unpack(
            ">I",
            payload[3:7]
        )[0]

        expected_crc = struct.unpack(
            ">I",
            payload[7:11]
        )[0]

        latitude = struct.unpack("<d", payload[11:19])[0]
        longitude = struct.unpack("<d", payload[19:27])[0]

        image_data = payload[27:]

        image_buffer = bytearray()
        image_buffer.extend(image_data)

        chunks_received = 1
        expected_chunk_id = 2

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

        pct = (
            len(image_buffer) * 100
        ) // total_img_len

        log(
            f"[ASSEMBLE] Chunk 1 — "
            f"{len(image_buffer)} / "
            f"{total_img_len} B "
            f"({pct}%)"
        )

        return

    # ========================================================
    # HUNTING MODE
    # ========================================================

    if state == STATE_HUNTING:

        log(
            f"[HUNT] ChunkID={chunk_id} "
            f"ChunkLen={chunk_len} "
            f"— discarding"
        )

        return

    # ========================================================
    # OUT OF ORDER CHECK
    # ========================================================

    if chunk_id != expected_chunk_id:

        log(
            f"[WARN] Out-of-order chunk "
            f"expected={expected_chunk_id} "
            f"got={chunk_id}"
        )

        img_aborted += 1

        reset_to_hunting(
            "out-of-order chunk"
        )

        return

    # ========================================================
    # APPEND IMAGE DATA
    # ========================================================

    image_data = payload[3:]

    image_buffer.extend(image_data)

    chunks_received += 1
    expected_chunk_id += 1

    log(
        f"[CHUNK] ID={chunk_id} "
        f"ChunkLen={chunk_len} "
        f"ImgBytes={len(image_data)}"
    )

    pct = (
        len(image_buffer) * 100
    ) // total_img_len

    log(
        f"[ASSEMBLE] Chunk {chunks_received} — "
        f"{len(image_buffer)} / "
        f"{total_img_len} B "
        f"({pct}%)"
    )

    # ========================================================
    # IMAGE COMPLETE
    # ========================================================

    if len(image_buffer) >= total_img_len:

        extra = (
            len(image_buffer)
            - total_img_len
        )

        if extra > 0:

            log(
                f"[INFO] Trimming "
                f"{extra} extra bytes"
            )

        image_bytes = bytes(
            image_buffer[:total_img_len]
        )

        log(
            f"\n[ASSEMBLE] *** COMPLETE *** "
            f"{len(image_bytes)} bytes "
            f"{chunks_received} chunks"
        )

        decode_and_save_jpeg(
            image_bytes,
            expected_crc
        )

        if _INFRARED_IMPORT_OK:
            try:
                image_np = cv2.imdecode(
                    np.frombuffer(image_bytes, dtype=np.uint8),
                    cv2.IMREAD_COLOR,
                )
                if image_np is not None:
                    img_ir, ir_results = run_infrared_detection(image_np)
                    log(
                        f"[IR] Infrared detection: "
                        f"{len(ir_results)} targets found"
                    )
            except Exception as _e:
                log(f"[IR] Infrared detection error: {_e}")

        if _SCENE_CHANGE_IMPORT_OK and has_reference_image():
            try:
                current_image = cv2.imdecode(
                    np.frombuffer(image_bytes, dtype=np.uint8),
                    cv2.IMREAD_COLOR,
                )
                if current_image is not None:
                    ref_filename, ref_image = get_latest_reference_image()
                    if ref_image is not None:
                        result = detect_scene_changes(
                            ref_image,
                            current_image,
                        )
                        summary = result.get("summary", {})
                        log(
                            f"[SCENE] Scene change detected: "
                            f"total={summary.get('total_changes', 0)} "
                            f"new_obj={summary.get('new_objects_count', 0)} "
                            f"status={summary.get('overall_status', 'UNKNOWN')}"
                        )
            except Exception as _e:
                log(f"[SCENE] Scene change detection error: {_e}")

        if image_start_time is not None:
            rx_time = time.time() - image_start_time
            log(
                f"[TIME] Image received in "
                f"{rx_time:.3f} seconds "
                f"using {chunks_received} chunks"
            )
            image_start_time = None

        reset_to_hunting(
            "image complete"
        )
# ============================================================
# MAIN LOOP
# ============================================================

while True:

    data = ser.read(4096)

    if not data:
        continue

    rx_buffer.extend(data)
    modem_buffer.extend(data)

    # ========================================================
    # PROCESS IMAGE DATA FIRST
    # ========================================================

    while True:

        start = rx_buffer.find(START_MARKER)

        if start < 0:

            if len(rx_buffer) > 100000:
                rx_buffer.clear()

            break

        end = rx_buffer.find(
            END_MARKER,
            start + len(START_MARKER)
        )

        if end < 0:
            break

        payload = rx_buffer[
            start + len(START_MARKER):
            end
        ]

        process_payload(payload)

        del rx_buffer[:end + len(END_MARKER)]


    # ========================================================
    # PRINT MODEM AT RESPONSES
    # ========================================================
    while b"\r\n" in modem_buffer:

        pos = modem_buffer.find(b"\r\n")
        line = modem_buffer[:pos]
        del modem_buffer[:pos + 2]

        if not line:
            continue

        # remove garbage bytes like <NUL>
        line = bytes(
            b for b in line
            if b in range(32, 127)
        )

        if not line:
            continue

        try:
            text = line.decode(
                "utf-8",
                errors="ignore"
            ).strip()
        except:
            continue

        if not text:
            continue

        # Ignore binary MQTT image packets
        if "+QMTRECV:" in text:
            continue

        # LIMIT PRINT FLOODING
        if len(text) < 100:
            log(f"[MODEM] {text}")