# eAge Tactical Vision & Surveillance Defence System

An end-to-end IoT, embedded hardware, and AI-driven surveillance defence system. The platform captures optical/thermal imagery from IP cameras connected to embedded STM32 PL boards, transmits binary chunks over GSM cellular networks using MQTT, decodes raw serial streams on a host PC with GPS telemetry unpacking and AES envelope decryption, and executes a 4-stage automated Artificial Intelligence Computer Vision pipeline.

---

## 🏗️ System Architecture Flow

```
                                      SYSTEM DATA PIPELINE
                                      --------------------

    +-----------------------+
    |  Hikvision IP Camera  |
    +-----------------------+
                | Ethernet (HTTP JPEG Snapshots)
                v
    +-----------------------+
    |  Transmitter PL Board |  <-- Embedded STM32 (Packets: Length + CRC32 + GPS Lat/Long Header)
    +-----------------------+
                | GSM Cellular Network / MQTT Broker
                v
    +-----------------------+
    |   Receiver PL Board   |  <-- Embedded STM32 (Subscribe MQTT -> USB UART Streaming)
    +-----------------------+
                | USB / UART Serial (COM11 @ 115200 baud)
                v
    +-------------------------------------------------------------------+
    |             Serial Ingestion & Telemetry Decoder                  |
    |                  (Image_decoder_with_GPS.py)                      |
    +-------------------------------------------------------------------+
        |                                                   |
        v (Reconstructed JPEG)                              v (Sidecar Telemetry JSON)
    received_images/image_YYYYMMDD.jpg                  received_images/image_YYYYMMDD.json
        |                                                   |
        +-------------------------+-------------------------+
                                  |
                                  v
    +-------------------------------------------------------------------+
    |             Vision Dashboard & AI Processing App                  |
    |                   (face_dist_obj_demo_app)                        |
    +-------------------------------------------------------------------+
                                  |
        +-------------------------+-------------------------+-------------------------+
        |                         |                         |                         |
        v                         v                         v                         v
 +------------------+     +------------------+     +------------------+     +------------------+
 | 🧑 Face Recogn.  |     | 🧍 Pose Distance |     | 📦 RGB Detection |     | 🔥 Infrared Detect|
 | (InsightFace/    |     | (YOLOv8-Pose +   |     | (YOLOv12n /      |     | (Custom YOLO     |
 |  FAISS Vector)   |     |  Focal Geometry) |     |  YOLOv8 COCO)    |     |  best.pt Model)  |
 +------------------+     +------------------+     +------------------+     +------------------+
        |                         |                         |                         |
        +-------------------------+-------------------------+-------------------------+
                                  |
                                  v
    +-------------------------------------------------------------------+
    |                    Relational SQLite Database                     |
    |                           (vision2.db)                            |
    +-------------------------------------------------------------------+
```

---

## 🛠️ Part 1: Hardware Transmission Layer (`board/`)

The embedded hardware stack handles image retrieval from field cameras, binary encapsulation, and wireless transmission. See [`board/README.md`](board/README.md) for detailed firmware build instructions.

* **Camera Layer**: Hikvision IP network camera connected via point-to-point Ethernet retrieving HTTP JPEG snapshots.
* **Transmitter Board**: STM32 PL board encapsulating payload length, CRC32 checksums, and double-precision GPS latitude/longitude into a binary header, chunking JPEG bytes, and publishing over GSM using MQTT.
* **Receiver Board**: STM32 PL board subscribing to MQTT image topics and forwarding chunked byte streams to the host PC over USB UART serial.

---

## 📡 Part 2: Image Decoder & Ingestion (`board/`)

The host-side decoder runs on the PC ingesting image chunks from the field hardware via two alternative paths:

### 2a — Serial Path (`Image_decoder_with_GPS.py`)

Listens on UART interface (`COM6` at 115200 baud) for AT command markers (`+QMTRECV`):

* **Header Telemetry Extraction**: Unpacks 27-byte Chunk 1 header containing total image size, CRC32 checksum, GPS Latitude, and GPS Longitude.
* **Cryptographic Decryption (`image_crypto/`)**: Transparently decrypts encrypted payload envelopes using AES keystores prior to frame reassembly.
* **CRC Verification & Output**: Verifies reconstructed frame CRC32 against header checksum, saves full-resolution JPEG frames to the database (`ai/vision2.db`), and writes sidecar GPS telemetry metadata alongside.

### 2b — MQTT Broker Path (`board/broker_receiver/`)

Connects directly to the HiveMQ broker, bypassing the serial/GSM hop entirely:

* **`mqtt_image_receiver.py`**: Uses `paho-mqtt` to subscribe directly to the `image/data` topic on the HiveMQ broker. Each incoming MQTT message is exactly one raw chunk body (no `+QMTRECV` framing required — that framing only exists on the serial modem path).
* **`image_decoder.py`**: Shared `ImageAssembler` class that handles the same V1/V2 assembly, AES-256-GCM / ChaCha20-Poly1305 decryption, CRC verification, and database persistence — the exact same code path as the serial decoder, fed from a different source.
* **Pipeline-free by design**: No `image_crypto` side-loads that trigger model downloads, no YOLO/Streamlit activation, no reference image management. Pure reception, reassembly, decryption, and database storage.
* **DB Persistence**: All reconstructed images are saved directly to `ai/vision2.db` via `db.db.insert_received_image()`.

---

## 🧠 Part 3: Vision Application & AI Pipelines (`face_dist_obj_demo_app/`)

The automated intelligence suite continuously processes incoming surveillance streams, visualizes annotated feeds, and logs records into an SQLite database (`vision2.db`).

### Computer Vision Pipeline Stage Details

1. **🧑 Face Recognition (`pipelines/face_recognition.py`)**:
   * Uses **InsightFace** (`FaceAnalysis`) for facial landmarking and feature extraction.
   * Generates 512-dimensional embedding vectors, normalizes using L2 norm, and performs cosine similarity search via **FAISS** index against enrolled profiles in `models/face_embeddings.npz`.

2. **🧍 Pose Distance Estimation (`pipelines/pose_distance.py`)**:
   * Uses **YOLOv8 Pose** (`models/yolov8n-pose.pt`) to detect 17 skeletal keypoint joints.
   * Calculates keypoint pixel dimensions and applies pinhole camera focal length geometry (`FOCAL_LENGTH = 896.0`) to estimate physical range/distance in meters.

3. **📦 General RGB Object Detection (`pipelines/object_detection/object_detector.py`)**:
   * Uses **YOLOv12n / YOLOv8** to identify tactical targets, vehicles, equipment, and personnel in standard optical daylight feeds.

4. **🔥 Thermal / Infrared Object Detection (`pipelines/infrared_detection.py`)**:
   * Uses a custom fine-tuned **YOLOv8 Thermal Model** (`models/best.pt`) optimized for infrared imagery.
   * Detects heat signatures and targets under complete darkness, fog, smoke, or adverse weather conditions.

### Database Persistence (`db/db.py`)
Stores structured detection outputs and location telemetry across tables:
* `input_images`: Tracks filename, path, raw BLOB data, GPS coordinates, and processing status (`NEW`, `PROCESSING`, `DONE`, `FAILED`).
* `face_results`: Stores facial recognition metadata and matched identities.
* `pose_results`: Stores detected keypoints and estimated physical distances.
* `object_results`: Stores RGB object classifications and bounding boxes.
* `infrared_results`: Stores infrared target detections and thermal bounding boxes.

---

## 🚀 Execution & Quick Start Guide

### 1. Install Dependencies
```bash
cd ai/face_dist_obj_demo_app
pip install -r requirements.txt
```

### 2. Reset / Initialize Database Schema
From the `face_dist_obj_demo_app` directory:
```bash
python reset_db.py
```

### 3. Launch Serial Ingestion & Telemetry Receiver
Run from the repository root (ensure `PORT` in `Image_decoder_with_GPS.py` matches your COM port):
```bash
cd board
python Image_decoder_with_GPS.py
```

### 4. Launch MQTT - reception directly from broker 
Run from the repository root 
```bash
cd board/broker_receiver
python mqtt_image_receiver.py
```
This connects directly to the HiveMQ broker, subscribes to the `image/data` topic, reassembles incoming image chunks, decrypts V2 envelopes transparently, and stores the reconstructed JPEGs + GPS metadata into `ai/vision2.db`. No serial modem, no GSM link, and no model downloads required.

### 5. Launch Streamlit Vision Dashboard
From the `face_dist_obj_demo_app` directory:
```bash
streamlit run app.py
```
Open your browser at `http://localhost:8501` to view live incoming feeds, GPS coordinates, and 4-stage AI detection overlays.
