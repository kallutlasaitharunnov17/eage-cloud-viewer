"""
Chunked JPEG reassembly for the STM32 defense image transfer, received DIRECTLY
from a HiveMQ MQTT broker.

Two on-the-wire formats are supported, matching the defense firmware and the
existing serial decoder board/Image_decoder_with_GPS.py:

  v1 (plaintext, GPS in the clear)
    Chunk 1 body: [id:1][len:2 BE][total_len:4 BE][crc32:4 BE]
                  [lat:8 LE double][lon:8 LE double][jpeg ...]
    Chunk N body: [id:1][len:2 BE][jpeg ...]

  v2 (encrypted envelope, GPS encrypted inside the ciphertext)
    Chunk 1 body: [id:1][len:2 BE][V2_MAGIC 0xE2 0x5C][envelope ...]
    Chunk N body: [id:1][len:2 BE][envelope ...]
    The reassembled envelope is verified + decrypted with the shared
    board/image_crypto package (AES-256-GCM / ChaCha20-Poly1305); the recovered
    plaintext is lat | lon | jpeg.

Each MQTT payload delivered by the broker is exactly one chunk body. There is no
+QMTRECV / START-END framing here (that only exists on the serial modem path).
"""

from __future__ import annotations

import json
import struct
import sys
import time
import zlib
from datetime import datetime
from pathlib import Path

from config import CRYPTO_CONFIG_PATH, DECRYPT_MODE, MIN_CHUNK_BODY

# ---------------------------------------------------------------------------
# DB support — save received images to the DB instead of filesystem
# ---------------------------------------------------------------------------
_DB_IMPORT_OK = False
_DB_IMPORT_ERR = ""
try:
    _REPO_ROOT = Path(__file__).resolve().parent.parent.parent
    _DB_PACKAGE_ROOT = _REPO_ROOT / "ai" / "face_dist_obj_demo_app"
    if str(_DB_PACKAGE_ROOT) not in sys.path:
        sys.path.insert(0, str(_DB_PACKAGE_ROOT))
    from db.db import insert_received_image, insert_result_log
    _DB_IMPORT_OK = True
except Exception as _e:
    _DB_IMPORT_OK = False
    _DB_IMPORT_ERR = str(_e)

# ---------------------------------------------------------------------------
# Reuse the shared crypto package (single crypto code path). image_crypto lives
# in the sibling board/ directory, so add it to sys.path once.
# ---------------------------------------------------------------------------
_BOARD_DIR = str(Path(__file__).resolve().parent.parent)
if _BOARD_DIR not in sys.path:
    sys.path.insert(0, _BOARD_DIR)

try:
    from image_crypto.envelope import V2_MAGIC
    from image_crypto.config import load_config as _load_crypto_config
    from image_crypto.keystore import KeyStore as _KeyStore
    from image_crypto.codec import decrypt_payload as _decrypt_payload

    _CRYPTO_IMPORT_OK = True
    _CRYPTO_IMPORT_ERR = ""
except Exception as _e:  # keep the receiver usable even if crypto libs are absent
    V2_MAGIC = b"\xE2\x5C"
    _CRYPTO_IMPORT_OK = False
    _CRYPTO_IMPORT_ERR = str(_e)


STATE_HUNTING = 0
STATE_ASSEMBLING = 1

# v1 chunk-1 fixed header: id(1)+len(2)+total(4)+crc(4)+lat(8)+lon(8) = 27
V1_CHUNK1_HEADER_LEN = 27
V1_CHUNK_HEADER_LEN = 3


def log(msg: str) -> None:
    # ts = datetime.now().strftime("%H:%M:%S.%f")[:-3]
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
    print(f"[{ts}] {msg}")


class ImageAssembler:
    """State machine that turns MQTT chunk bodies into saved JPEG files.

    Handles plaintext (v1, with GPS) and encrypted (v2) images transparently,
    exactly like board/Image_decoder_with_GPS.py, but fed from an MQTT broker.
    """

    def __init__(self, save_dir: str | None = None, decrypt_mode: str = DECRYPT_MODE) -> None:
        self.save_dir = None
        self.decrypt_mode = decrypt_mode

        # --- v1 plaintext assembly state ---
        self.state = STATE_HUNTING
        self.total_img_len = 0
        self.expected_crc = 0
        self.expected_chunk_id = 1
        self.chunks_received = 0
        self.image_buffer = bytearray()
        self.image_start_time: float | None = None
        self.latitude = 0.0
        self.longitude = 0.0

        # --- routing + v2 (encrypted) assembly state ---
        self.assembly_mode = "v1"   # "v1" plaintext | "v2" encrypted envelope
        self.v2_active = False
        self.v2_buf = bytearray()
        self.v2_expected_id = 1
        self.v2_total = 0

        # --- stats ---
        self.img_saved = 0
        self.img_aborted = 0
        self.max_image_size = 0
        self.last_saved_path: Path | None = None

        self._keystore = None

        if self.decrypt_mode in ("auto", "decrypt") and not _CRYPTO_IMPORT_OK:
            log(
                "[WARN] DECRYPT_MODE="
                f"'{self.decrypt_mode}' but image_crypto import failed: "
                f"{_CRYPTO_IMPORT_ERR}"
            )

    # ------------------------------------------------------------------ crypto
    def _decrypt_enabled(self) -> bool:
        return self.decrypt_mode in ("auto", "decrypt") and _CRYPTO_IMPORT_OK

    def _get_keystore(self):
        if self._keystore is None:
            cfg = _load_crypto_config(str(CRYPTO_CONFIG_PATH))
            self._keystore = _KeyStore.from_file(cfg.keys_file)
        return self._keystore

    # -------------------------------------------------------------- public API
    def process_chunk_body(self, body: bytes) -> Path | None:
        """Process one MQTT chunk body. Returns the saved path when an image
        completes, otherwise None."""
        if len(body) < MIN_CHUNK_BODY:
            log("[IGNORE] chunk body too small")
            return None

        chunk_id = body[0]
        chunk_len_field = struct.unpack(">H", body[1:3])[0]

        # v1 / v2 routing decision is taken on chunk 1 only.
        if chunk_id == 1:
            looks_v2 = len(body) >= 5 and body[3:5] == V2_MAGIC
            if self._decrypt_enabled() and looks_v2:
                if self.state == STATE_ASSEMBLING:
                    self.img_aborted += 1
                    self._reset_v1("new v2 image interrupted previous v1")
                self.assembly_mode = "v2"
            elif self.decrypt_mode == "decrypt":
                if looks_v2 and not _CRYPTO_IMPORT_OK:
                    log("[REJECT] v2 encrypted image received but image_crypto is unavailable")
                    self._reset_v1("crypto unavailable (decrypt required)")
                    return None
                elif looks_v2:
                    if self.state == STATE_ASSEMBLING:
                        self.img_aborted += 1
                        self._reset_v1("new v2 image interrupted previous v1")
                    self.assembly_mode = "v2"
                else:
                    log("[REJECT] plaintext image received but DECRYPT_MODE='decrypt'")
                    self._reset_v1("plaintext rejected (decrypt required)")
                    return None
            else:
                if self.v2_active:
                    self.img_aborted += 1
                    self._reset_v2("new v1 image interrupted previous v2")
                self.assembly_mode = "v1"

        if self.assembly_mode == "v2":
            return self._process_v2(body, chunk_id)

        return self._process_v1(body, chunk_id, chunk_len_field)

    # ------------------------------------------------------------- v1 (plain)
    def _process_v1(self, body: bytes, chunk_id: int, chunk_len_field: int) -> Path | None:
        if chunk_id == 1:
            return self._process_v1_first_chunk(body, chunk_len_field)

        if self.state == STATE_HUNTING:
            log(
                f"[HUNT] ChunkID={chunk_id} ChunkLenField={chunk_len_field} "
                "- discarding (no active image)"
            )
            return None

        if chunk_id < self.expected_chunk_id:
            log(
                f"[IGNORE] Duplicate/stale chunk "
                f"expected={self.expected_chunk_id} got={chunk_id}"
            )
            return None

        if chunk_id != self.expected_chunk_id:
            log(
                f"[WARN] Out-of-order chunk "
                f"expected={self.expected_chunk_id} got={chunk_id}"
            )
            self.img_aborted += 1
            self._reset_v1("out-of-order chunk")
            return None

        image_data = body[V1_CHUNK_HEADER_LEN:]
        self.image_buffer.extend(image_data)
        self.chunks_received += 1
        self.expected_chunk_id += 1

        log(
            f"[CHUNK] ID={chunk_id} ChunkLenField={chunk_len_field} "
            f"ImgBytes={len(image_data)}"
        )
        self._log_progress()
        return self._maybe_complete_v1()

    def _process_v1_first_chunk(self, body: bytes, chunk_len_field: int) -> Path | None:
        if len(body) < V1_CHUNK1_HEADER_LEN:
            log("[BAD] first chunk too short (need 27 bytes for header+GPS)")
            return None

        if self.state == STATE_ASSEMBLING:
            log("[WARN] New image started before previous image completed")
            self.img_aborted += 1
            self._reset_v1("new image interrupted previous")

        self.total_img_len = struct.unpack(">I", body[3:7])[0]
        self.expected_crc = struct.unpack(">I", body[7:11])[0]
        self.latitude = struct.unpack("<d", body[11:19])[0]
        self.longitude = struct.unpack("<d", body[19:27])[0]
        image_data = body[V1_CHUNK1_HEADER_LEN:]

        self.image_buffer = bytearray(image_data)
        self.chunks_received = 1
        self.expected_chunk_id = 2
        self.state = STATE_ASSEMBLING
        self.image_start_time = time.time()

        log(
            f"[CHUNK] ID=1 ChunkLenField={chunk_len_field} "
            f"TotalImgLen={self.total_img_len} "
            f"CRC=0x{self.expected_crc:08X} "
            f"ImgBytesHere={len(image_data)}"
        )
        log(f"[GPS ] Latitude : {self.latitude:.8f}")
        log(f"[GPS ] Longitude: {self.longitude:.8f}")
        self._log_progress()
        return self._maybe_complete_v1()

    def _maybe_complete_v1(self) -> Path | None:
        if self.total_img_len <= 0 or len(self.image_buffer) < self.total_img_len:
            return None

        extra = len(self.image_buffer) - self.total_img_len
        if extra > 0:
            log(f"[INFO] Trimming {extra} extra bytes")

        image_bytes = bytes(self.image_buffer[: self.total_img_len])
        log(
            f"\n[ASSEMBLE] *** COMPLETE *** "
            f"{len(image_bytes)} bytes {self.chunks_received} chunks"
        )

        saved = self._decode_and_save_jpeg(
            image_bytes, self.expected_crc, self.latitude, self.longitude
        )

        if self.image_start_time is not None:
            rx_time = time.time() - self.image_start_time
            log(f"[TIME] Image received in {rx_time:.3f} seconds")

        self._reset_v1("image complete")
        return saved

    def _reset_v1(self, reason: str = "") -> None:
        self.state = STATE_HUNTING
        self.expected_chunk_id = 1
        self.chunks_received = 0
        self.total_img_len = 0
        self.expected_crc = 0
        self.image_buffer = bytearray()
        self.image_start_time = None
        self.assembly_mode = "v1"
        log(f"[STATE] -> HUNTING  reason: {reason}")

    def _log_progress(self) -> None:
        if self.total_img_len <= 0:
            return
        pct = (len(self.image_buffer) * 100) // self.total_img_len
        log(
            f"[ASSEMBLE] Chunk {self.chunks_received} - "
            f"{len(self.image_buffer)} / {self.total_img_len} B ({pct}%)"
        )

    # ------------------------------------------------------- v2 (encrypted)
    def _process_v2(self, body: bytes, chunk_id: int) -> Path | None:
        data = body[3:]

        if chunk_id == 1:
            self.v2_buf = bytearray(data)
            self.v2_expected_id = 2
            self.v2_active = True
            self.v2_total = 0
            self._v2_try_total()
            log(
                "[V2] encrypted image start (GPS is encrypted). "
                f"have={len(self.v2_buf)} total={self.v2_total or '?'}"
            )
        else:
            if not self.v2_active:
                log(f"[V2] discard chunk {chunk_id} (no active image)")
                return None
            if chunk_id < self.v2_expected_id:
                log(f"[IGNORE] v2 duplicate/stale chunk "
                    f"expected={self.v2_expected_id} got={chunk_id}")
                return None
            if chunk_id != self.v2_expected_id:
                log(f"[WARN] v2 out-of-order chunk "
                    f"expected={self.v2_expected_id} got={chunk_id}")
                self.img_aborted += 1
                self._reset_v2("out-of-order chunk")
                return None
            self.v2_buf.extend(data)
            self.v2_expected_id += 1
            if not self.v2_total:
                self._v2_try_total()

        if self.v2_total and len(self.v2_buf) >= self.v2_total:
            saved = self._v2_finalize()
            self._reset_v2("v2 image complete")
            return saved
        return None

    def _v2_try_total(self) -> None:
        """Compute total envelope size once the 15-byte fixed header is present."""
        if self.v2_total:
            return
        if len(self.v2_buf) >= 15:
            ciphertext_len = struct.unpack(">I", self.v2_buf[9:13])[0]
            nonce_len = self.v2_buf[13]
            tag_len = self.v2_buf[14]
            self.v2_total = 15 + nonce_len + tag_len + ciphertext_len

    def _v2_finalize(self) -> Path | None:
        envelope = bytes(self.v2_buf[: self.v2_total])
        try:
            result = _decrypt_payload(envelope, self._get_keystore())
        except Exception as exc:
            log(f"[REJECT] decryption/authentication failed: {exc}")
            self.img_aborted += 1
            return None

        jpeg = result["jpeg"]
        log(
            f"[V2] decrypted OK  algo_id={result['algo_id']} "
            f"key_id={result['key_id']} counter={result['counter']}"
        )
        log(f"[GPS ] Latitude : {result['latitude']:.8f}")
        log(f"[GPS ] Longitude: {result['longitude']:.8f}")
        if not (len(jpeg) >= 4 and jpeg[:2] == b"\xFF\xD8" and jpeg[-2:] == b"\xFF\xD9"):
            log("[WARN] decrypted payload missing JPEG SOI/EOI markers")
        return self._save_image(jpeg, result["latitude"], result["longitude"])

    def _reset_v2(self, reason: str = "") -> None:
        self.v2_active = False
        self.v2_buf = bytearray()
        self.v2_expected_id = 1
        self.v2_total = 0
        self.assembly_mode = "v1"
        if reason:
            log(f"[V2] reset -> {reason}")

    # ------------------------------------------------------------- save / jpeg
    def _decode_and_save_jpeg(
        self, image_bytes: bytes, expected_crc: int, latitude, longitude
    ) -> Path | None:
        start_idx = image_bytes.find(b"\xFF\xD8")
        if start_idx < 0:
            log("[ABORT] JPEG START (FF D8) not found")
            self.img_aborted += 1
            return None

        end_idx = image_bytes.rfind(b"\xFF\xD9")
        if end_idx < 0:
            log("[ABORT] JPEG END (FF D9) not found")
            self.img_aborted += 1
            return None

        jpeg_data = image_bytes[start_idx : end_idx + 2]
        log(f"[JPEG ] START={start_idx} END={end_idx} size={len(jpeg_data)}")

        calc_crc = zlib.crc32(jpeg_data) & 0xFFFFFFFF
        log(f"[CRC32] Computed : 0x{calc_crc:08X}")
        if calc_crc == expected_crc:
            log("[CRC32] MATCH - integrity verified")
        else:
            log(f"[CRC32] MISMATCH expected=0x{expected_crc:08X}")

        return self._save_image(jpeg_data, latitude, longitude)

    def _save_image(self, img_bytes: bytes, latitude=None, longitude=None) -> Path | None:
        next_num = self.img_saved + 1
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"image_{timestamp}_{next_num:04d}.jpg"
        self.last_saved_path = None
        log(f"[DB] Persisting image {filename} to database")

        if _DB_IMPORT_OK:
            try:
                insert_received_image(
                    filename=filename,
                    source="mqtt",
                    path=None,
                    data=img_bytes,
                    latitude=latitude or 0.0,
                    longitude=longitude or 0.0,
                )
                self.img_saved = next_num
                log("[DB] Image saved to database")
            except Exception as db_err:
                log(f"[WARN] Failed to save to DB: {db_err}")
                return None
        else:
            log("[WARN] DB import unavailable; image was not persisted")
            return None

        if len(img_bytes) > self.max_image_size:
            self.max_image_size = len(img_bytes)
        log(
            f"[STATS] Saved={self.img_saved} "
            f"Aborted={self.img_aborted} "
            f"MaxImage={self.max_image_size} bytes"
        )
        return None
