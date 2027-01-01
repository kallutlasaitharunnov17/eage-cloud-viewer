
# import sys
# import uuid
# import zlib
# from pathlib import Path

# import streamlit as st
# import paho.mqtt.client as mqtt


# # Import existing image decoder
# receiver_dir = (
#     Path(__file__).resolve().parent
#     / "board"
#     / "broker_receiver"
# )

# sys.path.insert(0, str(receiver_dir))

# import image_decoder

# # Avoid printing location information in cloud logs
# image_decoder.log = lambda message: None

# from image_decoder import ImageAssembler


# # Receive image bytes in memory
# class LiveImageAssembler(ImageAssembler):

#     def __init__(self):
#         super().__init__(None, decrypt_mode="plain")
#         self.latest_image = None

#     def _decode_and_save_jpeg(
#         self, image_bytes, expected_crc,
#         latitude, longitude
#     ):

#         start = image_bytes.find(b"\xff\xd8")
#         end = image_bytes.rfind(b"\xff\xd9")

#         if start < 0 or end < start:
#             return None

#         jpeg = image_bytes[start:end + 2]

#         if zlib.crc32(jpeg) & 0xffffffff != expected_crc:
#             return None

#         self.latest_image = jpeg
#         return None


# def start_receiver():

#     config = st.secrets["mqtt"]

#     state = {
#         "assembler": LiveImageAssembler(),
#         "status": "Connecting",
#         "encrypted": False
#     }

#     def on_connect(
#         client, userdata, flags,
#         reason_code, properties
#     ):

#         if reason_code == 0:

#             state["status"] = "Connected"

#             client.subscribe(
#                 config["topic"],
#                 qos=int(config["qos"])
#             )

#         else:

#             state["status"] = "Connection failed"


#     def on_message(client, userdata, msg):

#         payload = msg.payload

#         if len(payload) < 3:
#             return

#         if payload[0] == 1:

#             state["encrypted"] = (
#                 payload[3:5] == b"\xe2\x5c"
#             )

#             if state["encrypted"]:
#                 state["status"] = "Encrypted image received"
#                 return

#             if len(payload) < 27:
#                 return

#             total_size = int.from_bytes(
#                 payload[3:7], "big"
#             )

#             if total_size > 10 * 1024 * 1024:
#                 return

#             state["assembler"] = LiveImageAssembler()

#         if state["encrypted"]:
#             return

#         state["assembler"].process_chunk_body(payload)

#         if state["assembler"].latest_image:

#             state["status"] = "Image received"


#     client = mqtt.Client(

#         mqtt.CallbackAPIVersion.VERSION2,

#         client_id=f"eage-viewer-{uuid.uuid4().hex[:8]}"

#     )

#     client.on_connect = on_connect
#     client.on_message = on_message

#     if config.get("username"):

#         client.username_pw_set(
#             config["username"],
#             config["password"]
#         )

#     if config.get("use_tls", True):
#         client.tls_set()

#     client.connect(
#         config["host"],
#         int(config["port"]),
#         60
#     )

#     state["client"] = client

#     st.session_state["live_receiver"] = state


# def stop_receiver():

#     state = st.session_state.pop(
#         "live_receiver", None
#     )

#     if state:

#         state["client"].disconnect()


# @st.fragment(run_every=1)
# def show_live_images():

#     st.subheader("Live MQTT Camera Image")

#     if "live_receiver" not in st.session_state:

#         if st.button("Start MQTT Receiver"):

#             try:
#                 start_receiver()

#             except Exception:
#                 st.error("MQTT connection failed")
#                 return

#         else:
#             st.info("Click Start MQTT Receiver")
#             return

#     state = st.session_state["live_receiver"]

#     if st.button("Stop Receiver"):

#         stop_receiver()
#         st.rerun()

#     # Process incoming MQTT messages while UI is active
#     for _ in range(5):

#         rc = state["client"].loop(timeout=0.05)

#         if rc != mqtt.MQTT_ERR_SUCCESS:

#             st.warning("MQTT disconnected. Restart receiver.")
#             stop_receiver()
#             return

#     st.write("MQTT Status:", state["status"])

#     if state["encrypted"]:

#         st.warning(
#             "Encrypted image received. "
#             "Authorized decryption configuration required."
#         )

#     elif state["assembler"].latest_image:

#         st.image(
#             state["assembler"].latest_image,
#             caption="Latest Camera Image",
#             use_container_width=True
#         )

#     else:

#         st.info("Waiting for image chunks...")



"""Session-scoped live MQTT JPEG viewer and optional demo-only cloud writer."""
import queue
import threading
import time
import uuid
import zlib
from datetime import datetime, timezone

import paho.mqtt.client as mqtt
from supabase import create_client

MAX_IMAGE = 10 * 1024 * 1024
SESSION_TIMEOUT = 60


class V1Assembler:
    """V1 STM32 format: first chunk has size, CRC and 16 GPS bytes."""
    def __init__(self):
        self.reset()

    def reset(self):
        self.size = 0
        self.crc = 0
        self.next_id = 0
        self.buffer = bytearray()

    def feed(self, payload):
        if len(payload) < 3:
            return None, ""
        if len(payload) > MAX_IMAGE + 27:
            self.reset()
            return None, "Chunk exceeds allowed size"
        chunk_id = payload[0]
        if chunk_id == 1:
            self.reset()
            if payload[3:5] == b"\xe2\x5c":
                return None, "Encrypted V2 image: authorized decoder required"
            if len(payload) < 27:
                return None, "Invalid first chunk"
            self.size = int.from_bytes(payload[3:7], "big")
            self.crc = int.from_bytes(payload[7:11], "big")
            if not 4 <= self.size <= MAX_IMAGE:
                self.reset()
                return None, "Image size outside allowed range"
            self.buffer.extend(payload[27:])
            self.next_id = 2
        elif self.next_id:
            if chunk_id < self.next_id:
                return None, ""
            if chunk_id != self.next_id:
                self.reset()
                return None, "Missing or out-of-order chunk"
            self.buffer.extend(payload[3:])
            self.next_id += 1
        else:
            return None, ""

        if len(self.buffer) > self.size:
            self.reset()
            return None, "Image exceeds declared size"
        if len(self.buffer) != self.size:
            return None, ""
        image = bytes(self.buffer)
        crc = self.crc
        self.reset()
        if not image.startswith(b"\xff\xd8") or not image.endswith(b"\xff\xd9"):
            return None, "Invalid JPEG markers"
        if (zlib.crc32(image) & 0xFFFFFFFF) != crc:
            return None, "JPEG CRC mismatch"
        return image, ""


class LiveReceiver:
    def __init__(self, settings, writer=None):
        self.settings = dict(settings)
        self.writer = dict(writer) if writer else None
        self.lock = threading.Lock()
        self.stop_event = threading.Event()
        self.pending = queue.Queue(maxsize=16)
        self.assembler = V1Assembler()
        self.latest = None
        self.received = 0
        self.saved = 0
        self.failed = 0
        self.dropped = 0
        self.status = "Connecting"
        self.last_error = ""
        self.last_touch = time.monotonic()
        self.client = None
        self.thread = None

    def start(self):
        topic = str(self.settings["topic"])
        if not topic or "#" in topic or "+" in topic:
            raise ValueError("Use an exact MQTT topic")
        if self.settings.get("username") and not self.settings.get("use_tls", True):
            raise ValueError("MQTT credentials require TLS")

        # Public/shared test topics may be previewed, but never auto-archived.
        if self.writer:
            tls = bool(self.settings.get("use_tls", True))
            host = str(self.settings["host"]).lower()
            if (not tls or not self.settings.get("username")
                    or host == "broker.hivemq.com" or topic == "image/data"):
                raise ValueError("Auto-save requires an approved authenticated TLS broker and dedicated topic")

        client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id=f"eage-viewer-{uuid.uuid4().hex[:12]}",
            protocol=mqtt.MQTTv311,
        )
        if self.settings.get("username"):
            client.username_pw_set(
                self.settings["username"], self.settings["password"]
            )
        if self.settings.get("use_tls", True):
            client.tls_set()
        client.on_connect = self._on_connect
        client.on_subscribe = self._on_subscribe
        client.on_disconnect = self._on_disconnect
        client.on_message = self._on_message
        self.client = client
        client.connect_async(
            self.settings["host"], int(self.settings["port"]), 60
        )
        client.loop_start()
        self.thread = threading.Thread(target=self._work, daemon=True)
        self.thread.start()

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        self.assembler.reset()
        if reason_code == 0:
            with self.lock:
                self.status = "Subscribing"
            client.subscribe(self.settings["topic"], qos=int(self.settings.get("qos", 2)))
        else:
            with self.lock:
                self.status = "Connection rejected"

    def _on_subscribe(self, client, userdata, mid, reason_codes, properties):
        failed = any(getattr(code, "is_failure", False) for code in reason_codes)
        with self.lock:
            self.status = "Subscription rejected" if failed else "Connected"

    def _on_disconnect(self, client, userdata, flags, reason_code, properties):
        self.assembler.reset()
        with self.lock:
            self.status = "Stopped" if self.stop_event.is_set() else "Disconnected / reconnecting"

    def _on_message(self, client, userdata, msg):
        if self.stop_event.is_set() or msg.topic != self.settings["topic"] or msg.retain:
            return
        image, error = self.assembler.feed(msg.payload)
        if error:
            with self.lock:
                self.last_error = error
        if image is None:
            return
        stamp = datetime.now(timezone.utc)
        name = f"image_{stamp:%Y%m%d_%H%M%S_%f}_{uuid.uuid4().hex[:8]}.jpg"
        frame = {"data": image, "filename": name, "received_at": stamp.isoformat()}
        with self.lock:
            if self.stop_event.is_set():
                return
            self.latest = frame
            self.received += 1
            self.last_error = ""
            if self.writer:
                try:
                    self.pending.put_nowait(frame)
                except queue.Full:
                    self.dropped += 1
                    self.last_error = "Upload queue full; a capture was not saved"

    def touch(self):
        with self.lock:
            self.last_touch = time.monotonic()

    def stop(self):
        with self.lock:
            self.stop_event.set()
            self.status = "Stopping"
        if self.client:
            self.client.disconnect()
            self.client.loop_stop()

    def _work(self):
        writer_client = None
        while True:
            with self.lock:
                idle = time.monotonic() - self.last_touch > SESSION_TIMEOUT
            if idle and not self.stop_event.is_set():
                self.stop()
            try:
                frame = self.pending.get(timeout=0.5)
            except queue.Empty:
                if self.stop_event.is_set():
                    break
                continue

            try:
                if writer_client is None:
                    writer_client = create_client(self.writer["url"], self.writer["key"])
                    auth = writer_client.auth.sign_in_with_password({
                        "email": self.writer["email"], "password": self.writer["password"]
                    })
                    if auth.session is None:
                        raise RuntimeError("Writer authentication failed")

                path = "writer-test/original/" + frame["filename"]
                writer_client.storage.from_("demo-images").upload(
                    path, frame["data"], {"content-type": "image/jpeg"}
                )
                writer_client.table("demo_images").insert({
                    "filename": frame["filename"],
                    "source": "mqtt",
                    "received_at": frame["received_at"],
                    "image_size": len(frame["data"]),
                    "status": "received",
                    "storage_path": path,
                }).execute()
                with self.lock:
                    self.saved += 1
            except Exception as exc:
                with self.lock:
                    self.failed += 1
                    self.last_error = f"Cloud upload failed ({type(exc).__name__})"
                # No automatic blind retry: a previous upload may already exist.
                writer_client = None
            finally:
                self.pending.task_done()
        with self.lock:
            self.status = "Stopped"

    def snapshot(self):
        with self.lock:
            return {
                "status": self.status, "latest": self.latest,
                "received": self.received, "saved": self.saved,
                "failed": self.failed, "dropped": self.dropped,
                "pending": self.pending.qsize(),
                "running": not self.stop_event.is_set(),
                "draining": bool(self.thread and self.thread.is_alive() and self.stop_event.is_set()),
                "last_error": self.last_error,
                "auto_save": bool(self.writer),
            }


def start_receiver():
    import streamlit as st

    settings = dict(st.secrets["mqtt"])
    writer = None
    if settings.get("auto_save", False):
        reader = st.secrets["supabase"]
        account = st.secrets["supabase_writer"]
        writer = {
            "url": reader["url"], "key": reader["key"],
            "email": account["email"], "password": account["password"],
        }
    receiver = LiveReceiver(settings, writer)
    receiver.start()
    st.session_state["live_receiver"] = receiver
    return receiver


def stop_receiver():
    import streamlit as st
    receiver = st.session_state.get("live_receiver")
    if receiver and not receiver.stop_event.is_set():
        receiver.stop()


def show_live_images():
    """Compatibility function for the previous viewer."""
    import streamlit as st

    @st.fragment(run_every=2)
    def render():
        receiver = st.session_state.get("live_receiver")
        if receiver is None or not receiver.snapshot()["running"]:
            if st.button("Start MQTT Receiver"):
                try:
                    start_receiver()
                    st.rerun()
                except Exception:
                    st.error("Check MQTT and writer configuration.")
            return
        receiver.touch()
        if st.button("Stop Receiver"):
            stop_receiver()
            st.rerun()
        view = receiver.snapshot()
        st.write("MQTT status:", view["status"])
        if view["latest"]:
            st.image(view["latest"]["data"], use_container_width=True)
        else:
            st.info("Waiting for a complete image.")
        if view["last_error"]:
            st.warning(view["last_error"])

    render()





