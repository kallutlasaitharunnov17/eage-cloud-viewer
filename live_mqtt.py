
import sys
import uuid
import zlib
from pathlib import Path

import streamlit as st
import paho.mqtt.client as mqtt


# Import existing image decoder
receiver_dir = (
    Path(__file__).resolve().parent
    / "board"
    / "broker_receiver"
)

sys.path.insert(0, str(receiver_dir))

import image_decoder

# Avoid printing location information in cloud logs
image_decoder.log = lambda message: None

from image_decoder import ImageAssembler


# Receive image bytes in memory
class LiveImageAssembler(ImageAssembler):

    def __init__(self):
        super().__init__(None, decrypt_mode="plain")
        self.latest_image = None

    def _decode_and_save_jpeg(
        self, image_bytes, expected_crc,
        latitude, longitude
    ):

        start = image_bytes.find(b"\xff\xd8")
        end = image_bytes.rfind(b"\xff\xd9")

        if start < 0 or end < start:
            return None

        jpeg = image_bytes[start:end + 2]

        if zlib.crc32(jpeg) & 0xffffffff != expected_crc:
            return None

        self.latest_image = jpeg
        return None


def start_receiver():

    config = st.secrets["mqtt"]

    state = {
        "assembler": LiveImageAssembler(),
        "status": "Connecting",
        "encrypted": False
    }

    def on_connect(
        client, userdata, flags,
        reason_code, properties
    ):

        if reason_code == 0:

            state["status"] = "Connected"

            client.subscribe(
                config["topic"],
                qos=int(config["qos"])
            )

        else:

            state["status"] = "Connection failed"


    def on_message(client, userdata, msg):

        payload = msg.payload

        if len(payload) < 3:
            return

        if payload[0] == 1:

            state["encrypted"] = (
                payload[3:5] == b"\xe2\x5c"
            )

            if state["encrypted"]:
                state["status"] = "Encrypted image received"
                return

            if len(payload) < 27:
                return

            total_size = int.from_bytes(
                payload[3:7], "big"
            )

            if total_size > 10 * 1024 * 1024:
                return

            state["assembler"] = LiveImageAssembler()

        if state["encrypted"]:
            return

        state["assembler"].process_chunk_body(payload)

        if state["assembler"].latest_image:

            state["status"] = "Image received"


    client = mqtt.Client(

        mqtt.CallbackAPIVersion.VERSION2,

        client_id=f"eage-viewer-{uuid.uuid4().hex[:8]}"

    )

    client.on_connect = on_connect
    client.on_message = on_message

    if config.get("username"):

        client.username_pw_set(
            config["username"],
            config["password"]
        )

    if config.get("use_tls", True):
        client.tls_set()

    client.connect(
        config["host"],
        int(config["port"]),
        60
    )

    state["client"] = client

    st.session_state["live_receiver"] = state


def stop_receiver():

    state = st.session_state.pop(
        "live_receiver", None
    )

    if state:

        state["client"].disconnect()


@st.fragment(run_every=1)
def show_live_images():

    st.subheader("Live MQTT Camera Image")

    if "live_receiver" not in st.session_state:

        if st.button("Start MQTT Receiver"):

            try:
                start_receiver()

            except Exception:
                st.error("MQTT connection failed")
                return

        else:
            st.info("Click Start MQTT Receiver")
            return

    state = st.session_state["live_receiver"]

    if st.button("Stop Receiver"):

        stop_receiver()
        st.rerun()

    # Process incoming MQTT messages while UI is active
    for _ in range(5):

        rc = state["client"].loop(timeout=0.05)

        if rc != mqtt.MQTT_ERR_SUCCESS:

            st.warning("MQTT disconnected. Restart receiver.")
            stop_receiver()
            return

    st.write("MQTT Status:", state["status"])

    if state["encrypted"]:

        st.warning(
            "Encrypted image received. "
            "Authorized decryption configuration required."
        )

    elif state["assembler"].latest_image:

        st.image(
            state["assembler"].latest_image,
            caption="Latest Camera Image",
            use_container_width=True
        )

    else:

        st.info("Waiting for image chunks...")
