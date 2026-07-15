import serial
import struct
import zlib
import os
import time
import sqlite3
from datetime import datetime

# ============================================================
# CONFIG
# ============================================================

PORT = "COM11"
BAUDRATE = 115200

# MQTT framing
START_MARKER = bytes.fromhex(
    "0D 0A "
    "2B 51 4D 54 52 45 43 56 3A 20 30 2C 30 2C "
    "22 69 6D 61 67 65 2F 64 61 74 61 22 2C 22"
)

END_MARKER = bytes.fromhex("22 0D 0A")

QMSTAT_MARKER = bytes.fromhex(
    "0D 0A "
    "2B 51 4D 54 53 54 41 54 3A 20 30 2C 31 "
    "0D 0A"
)

KEEPALIVE_CMD = bytes.fromhex(
    "41 54 2B 51 4D 54 53 55 42 3D 30 2C 31 2C 22 "
    "63 6F 6E 6E 65 63 74 69 6F 6E 2F 6B 65 65 70 "
    "61 6C 69 76 65 22 2C 32 0D 0D 0A 4F 4B 0D 0A"
)

KEEPALIVE_RSP = bytes.fromhex(
    "0D 0A 2B 51 4D 54 53 55 42 3A 20 30 2C 31 2C "
    "30 2C 32 0D 0A"
)

# ============================================================
# STATE
# ============================================================

STATE_HUNTING = 0
STATE_ASSEMBLING = 1

state = STATE_HUNTING

total_img_len = 0
expected_crc = 0
latitude = 0.0
longitude = 0.0

expected_chunk_id = 1
chunks_received = 0

img_saved = 0
img_aborted = 0

image_start_time = None
max_image_size = 0

image_buffer = bytearray()
modem_buffer = bytearray()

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
    global latitude
    global longitude

    state = STATE_HUNTING
    expected_chunk_id = 1
    chunks_received = 0
    total_img_len = 0
    expected_crc = 0
    latitude = 0.0
    longitude = 0.0
    image_buffer = bytearray()

    log(f"[STATE] -> HUNTING  reason: {reason}")

# ============================================================
# SAVE IMAGE
# ============================================================

def save_image(img_bytes):

    global img_saved
    global max_image_size
    global latitude
    global longitude

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    img_saved += 1

    filename = f"image_{timestamp}_{img_saved:04d}.jpg"

    db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "face_dist_obj_demo_app", "vision2.db")
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO input_images (filename, path, data, latitude, longitude, status) VALUES (?, ?, ?, ?, ?, 'NEW')",
            (filename, "", sqlite3.Binary(img_bytes), latitude, longitude)
        )
        conn.commit()
        conn.close()
        log(f"[DB SAVE] -> {filename} ({len(img_bytes)} bytes) GPS=({latitude:.8f}, {longitude:.8f})")
    except Exception as e:
        log(f"[DB ERROR] Failed to save to DB: {e}")

    if len(img_bytes) > max_image_size:
        max_image_size = len(img_bytes)

    log(
        f"[STATS] Saved={img_saved} Aborted={img_aborted} MaxImage={max_image_size} bytes"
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

    save_image(jpeg_data)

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
    global latitude
    global longitude

    if len(payload) < 3:
        log("[IGNORE] payload too small")
        return

    chunk_id = payload[0]

    chunk_len = struct.unpack(
        ">H",
        payload[1:3]
    )[0]

    # ========================================================
    # FIRST CHUNK
    # ========================================================

    if chunk_id == 1:

        image_start_time = time.time()

        if len(payload) < 27:
            log("[BAD] first chunk too short (GPS data missing)")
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

        if image_start_time is not None:
            rx_time = time.time() - image_start_time
            log(
                f"[TIME] Image received in "
                f"{rx_time:.3f} seconds"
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


    # ========================================================
    # PRINT MODEM AT RESPONSES
    # ========================================================
    modem_buffer.extend(data)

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

        log(f"[MODEM] {text}")

    # ========================================================
    # REMOVE KEEPALIVE COMMAND
    # ========================================================
    while True:

        pos = rx_buffer.find(KEEPALIVE_CMD)

        if pos < 0:
            break

        log("[IGNORE] AT+QMTSUB keepalive")

        del rx_buffer[
            pos:
            pos + len(KEEPALIVE_CMD)
        ]

    # ========================================================
    # REMOVE KEEPALIVE RESPONSE
    # ========================================================
    while True:

        pos = rx_buffer.find(KEEPALIVE_RSP)

        if pos < 0:
            break

        log("[IGNORE] +QMTSUB keepalive response")

        del rx_buffer[
            pos:
            pos + len(KEEPALIVE_RSP)
        ]
    # ========================================================
    # REMOVE +QMSTAT: 0,1
    # ========================================================

    while True:

        pos = rx_buffer.find(QMSTAT_MARKER)

        if pos < 0:
            break

        log("[IGNORE] +QMSTAT: 0,1")

        del rx_buffer[
            pos:
            pos + len(QMSTAT_MARKER)
        ]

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