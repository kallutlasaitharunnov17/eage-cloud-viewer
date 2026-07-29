#!/usr/bin/env python3
"""
Subscribe to a HiveMQ MQTT broker, receive image chunks published by the STM32
defense firmware, reassemble them and (if encrypted) decrypt them into JPEG files.

This is the DIRECT-FROM-BROKER counterpart of board/Image_decoder_with_GPS.py:
that script reads the same chunk stream off a serial COM port (via the modem's
+QMTRECV framing); this one connects straight to the broker with paho-mqtt.

Protocol matches the firmware (Core/Src/ImageTransferThroughSIM.c):
  * v1 plaintext chunks carry GPS in chunk 1
  * v2 chunks carry an encrypted envelope (GPS encrypted inside)
Decryption reuses the shared board/image_crypto package.

Usage:
  pip install -r requirements.txt
  python mqtt_image_receiver.py                 # uses config.py defaults
  python mqtt_image_receiver.py --topic image/data --decrypt-mode auto

Reconstructed images (and GPS .json sidecars) are saved under:
  ai/received_images/
"""

from __future__ import annotations

import argparse
import ssl
import sys
import uuid
from pathlib import Path

import paho.mqtt.client as mqtt

import config
from config import (
    DECRYPT_MODE,
    MQTT_BROKER_HOST,
    MQTT_BROKER_PORT,
    MQTT_KEEPALIVE_S,
    MQTT_QOS,
    MQTT_TOPIC,
)
from image_decoder import ImageAssembler, log


class HiveMQImageReceiver:
    def __init__(
        self,
        output_dir: Path | None,
        topic: str,
        qos: int,
        decrypt_mode: str,
    ) -> None:
        self.assembler = ImageAssembler(output_dir, decrypt_mode=decrypt_mode)
        self.topic = topic
        self.qos = qos
        self.chunks_seen = 0

    def on_connect(self, client, userdata, flags, rc, properties=None) -> None:
        if rc != 0:
            log(f"[MQTT] Connect failed rc={rc}")
            return
        log(f"[MQTT] Connected to {MQTT_BROKER_HOST}:{MQTT_BROKER_PORT}")
        client.subscribe(self.topic, qos=self.qos)
        log(f"[MQTT] Subscribed to '{self.topic}' (QoS {self.qos})")

    def on_disconnect(self, client, userdata, *args) -> None:
        # paho v2 passes (client, userdata, disconnect_flags, rc, properties);
        # accept a flexible signature so we keep working across minor versions.
        rc = args[-2] if len(args) >= 2 else (args[0] if args else "?")
        log(f"[MQTT] Disconnected (rc={rc}). paho will auto-reconnect on loop_forever().")

    def on_message(self, client, userdata, msg: mqtt.MQTTMessage) -> None:
        if msg.topic != self.topic:
            return
        self.chunks_seen += 1
        log(f"[MQTT] Chunk message #{self.chunks_seen} ({len(msg.payload)} bytes)")
        saved = self.assembler.process_chunk_body(msg.payload)
        if saved is not None:
            log(f"[DONE] Image saved at: {saved}")

    def run(self) -> None:
        client_id = f"eage-def-image-rx-{uuid.uuid4().hex[:8]}"
        client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id=client_id,
            protocol=mqtt.MQTTv311,
        )
        client.on_connect = self.on_connect
        client.on_disconnect = self.on_disconnect
        client.on_message = self.on_message

        if getattr(config, "MQTT_USERNAME", None):
            client.username_pw_set(config.MQTT_USERNAME, config.MQTT_PASSWORD)

        if getattr(config, "USE_TLS", False):
            client.tls_set(
                ca_certs=getattr(config, "TLS_CA_CERTS", None),
                certfile=getattr(config, "TLS_CERTFILE", None),
                keyfile=getattr(config, "TLS_KEYFILE", None),
                cert_reqs=ssl.CERT_REQUIRED,
                tls_version=ssl.PROTOCOL_TLS_CLIENT,
            )
            log("[MQTT] TLS enabled")

        if self.assembler.save_dir is not None:
            log(f"[INIT] Output directory: {self.assembler.save_dir.resolve()}")
        else:
            log("[INIT] Output storage: database only")
        log(f"[INIT] Client ID: {client_id}")
        log(f"[INIT] Decrypt mode: {self.assembler.decrypt_mode}")
        log(f"[INIT] Waiting for image chunks on '{self.topic}' ...")

        client.connect(MQTT_BROKER_HOST, MQTT_BROKER_PORT, keepalive=MQTT_KEEPALIVE_S)
        client.loop_forever()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Receive/reassemble/decrypt JPEG images from a HiveMQ broker."
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help=f"Directory for reconstructed JPEGs (default: {Path('ai') / 'received_images'})",
    )
    parser.add_argument(
        "--topic",
        default=MQTT_TOPIC,
        help=f"MQTT topic to subscribe to (default: '{MQTT_TOPIC}')",
    )
    parser.add_argument(
        "--qos",
        type=int,
        default=MQTT_QOS,
        choices=(0, 1, 2),
        help=f"MQTT QoS (default: {MQTT_QOS})",
    )
    parser.add_argument(
        "--decrypt-mode",
        default=DECRYPT_MODE,
        choices=("plain", "auto", "decrypt"),
        help=f"How to handle incoming images (default: '{DECRYPT_MODE}')",
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    receiver = HiveMQImageReceiver(
        output_dir=None,
        topic=args.topic,
        qos=args.qos,
        decrypt_mode=args.decrypt_mode,
    )
    try:
        receiver.run()
    except KeyboardInterrupt:
        log("[EXIT] Stopped by user")
        return 0
    except Exception as exc:  # noqa: BLE001 - top-level guard
        log(f"[FATAL] {exc}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
