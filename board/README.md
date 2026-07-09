# Image Transmission over GSM using MQTT for Defence Application

## Overview

This project demonstrates end-to-end image transmission between two embedded systems over a GSM network and do AI analysis for Face detection, Object detection, distance calculation.

A Hikvision IP camera captures images that are retrieved by the transmitter PL board through Ethernet. The transmitter converts each image into fixed-size chunks and publishes them through an MQTT broker using the GSM modem.

The receiver PL board subscribes to the MQTT topic, receives all image chunks, and forwards the complete image data to a PC over USB (UART). A Python application reconstructs the original JPEG image and stores it on the PC.Then fed for AI analysis.

---

# System Architecture

```
                Ethernet
        +----------------------+
        | Hikvision IP Camera  |
        +----------------------+
                  |
                  |
        Point-to-Point Ethernet
                  |
                  |
      +--------------------------+
      |  Transmitter PL Board     |
      |                          |
      | Camera Snapshot          |
      | JPEG Chunking            |
      | MQTT Publish             |
      +--------------------------+
                  |
             GSM Network
                  |
             MQTT Broker
                  |
      +--------------------------+
      |   Receiver PL Board      |
      | MQTT Subscribe          |
      | Image Reassembly Buffer |
      | USB UART Output         |
      +--------------------------+
                  |
                USB
                  |
      +--------------------------+
      |         PC               |
      | Python Reconstruction    |
      | JPEG Storage             |
      | AI analysis              |
      +--------------------------+
```

---

# Purpose

The objective of this project is to provide reliable image transmission over a GSM network using MQTT.

The project demonstrates

- IP camera integration with PL board
- Ethernet communication
- HTTP JPEG snapshot retrieval
- Image chunking
- MQTT-based wireless transmission
- UART streaming
- Python-based image reconstruction
- End-to-end image verification

---

# Hardware Requirements

## Transmitter Side

- STM32 PL Board
- Hikvision Network Camera
- Ethernet Cable (Point-to-Point)
- External Power Supply

### Connections
![Hardware setup](image.png)

Camera
→ Ethernet
→ STM32 PL Board

PL Board
→ External Power Supply

Camera
→ Separate Power Supply

---

## Receiver Side

- STM32 PL Board
- USB Cable
- PC
- External Power Supply

### Connections

PL Board
→ USB
→ PC

PL Board
→ External Power Supply

---

# Project Workflow

## Transmitter

1. Initialize Ethernet.
2. Initialize GSM modem.
3. Connect to MQTT broker.
4. Capture JPEG snapshot from camera.
5. Split image into fixed-size chunks.
6. Publish every chunk through MQTT.
7. Repeat for the next image.

---

## Receiver

1. Initialize GSM modem.
2. Connect to MQTT broker.
3. Subscribe to image topic.
4. Receive image chunks.
5. Forward received data to PC using USB UART.

---

## PC Python Software

1. Read incoming serial data.
2. Detect image start and end markers.
3. Extract chunk payloads.
4. Reconstruct JPEG image.
5. Save image to disk.
6. Display image statistics.

---

# Build Instructions

## Transmitter

1. Open the project in STM32CubeIDE.
2. Build the project.
3. Flash the firmware.
4. Connect Ethernet.
5. Power the board.

---

## Receiver

1. Open receiver project.
2. Build firmware.
3. Flash firmware.
4. Connect USB.
5. Power the board.

---

# Running the Python Application

Open terminal

```
python receiver.py
```

Update the COM port inside the script if necessary.

Example

```
COM6
```

---

# Testing Procedure

## Step 1

Power ON

- Camera
- Transmitter Board
- Receiver Board

---

## Step 2

Verify

- Camera reachable through Ethernet
- GSM network available
- MQTT connection successful

---

## Step 3

Start the Python application.

---

## Step 4

The transmitter captures an image.

---

## Step 5

Image chunks are published over MQTT.

---

## Step 6

Receiver forwards all chunks to the PC.

---

## Step 7

Python reconstructs the image.

---

## Step 8

Verify

- Image saved successfully
- Image is not corrupted
- Number of chunks received
- Image reception time

---

# Expected Output

The Python console displays

- Image Number
- Total Chunks
- Image Size
- Reception Time
- Reconstruction Status

Example

```
[12:41:54.286] [CHUNK] ID=1 ChunkLenField=10239 TotalImgLen=103433 CRC=0xEB07A6B3 ImgBytesHere=10229
[12:41:54.286] [ASSEMBLE] Chunk 1 - 10229 / 103433 B (9%)
[12:42:01.159] [MQTT] Chunk message #256 (10240 bytes)
[12:42:01.160] [CHUNK] ID=2 ChunkLenField=10239 ImgBytes=10237
[12:42:01.160] [ASSEMBLE] Chunk 2 - 20466 / 103433 B (19%)
[12:42:08.005] [MQTT] Chunk message #257 (10240 bytes)
[12:42:08.006] [CHUNK] ID=3 ChunkLenField=10239 ImgBytes=10237
[12:42:08.006] [ASSEMBLE] Chunk 3 - 30703 / 103433 B (29%)
[12:42:15.454] [MQTT] Chunk message #258 (10240 bytes)
[12:42:15.454] [CHUNK] ID=4 ChunkLenField=10239 ImgBytes=10237
[12:42:15.454] [ASSEMBLE] Chunk 4 - 40940 / 103433 B (39%)
[12:42:21.864] [MQTT] Chunk message #259 (10240 bytes)
[12:42:21.864] [CHUNK] ID=5 ChunkLenField=10239 ImgBytes=10237
[12:42:21.864] [ASSEMBLE] Chunk 5 - 51177 / 103433 B (49%)
[12:42:28.743] [MQTT] Chunk message #260 (10240 bytes)
[12:42:28.743] [CHUNK] ID=6 ChunkLenField=10239 ImgBytes=10237
[12:42:28.743] [ASSEMBLE] Chunk 6 - 61414 / 103433 B (59%)
[12:42:35.699] [MQTT] Chunk message #261 (10240 bytes)
[12:42:35.699] [CHUNK] ID=7 ChunkLenField=10239 ImgBytes=10237
[12:42:35.700] [ASSEMBLE] Chunk 7 - 71651 / 103433 B (69%)
[12:42:42.628] [MQTT] Chunk message #262 (10240 bytes)
[12:42:42.629] [CHUNK] ID=8 ChunkLenField=10239 ImgBytes=10237
[12:42:42.629] [ASSEMBLE] Chunk 8 - 81888 / 103433 B (79%)
[12:42:49.536] [MQTT] Chunk message #263 (10240 bytes)
[12:42:49.536] [CHUNK] ID=9 ChunkLenField=10239 ImgBytes=10237
[12:42:49.536] [ASSEMBLE] Chunk 9 - 92125 / 103433 B (89%)
[12:42:56.832] [MQTT] Chunk message #264 (10240 bytes)
[12:42:56.832] [CHUNK] ID=10 ChunkLenField=10239 ImgBytes=10237
[12:42:56.832] [ASSEMBLE] Chunk 10 - 102362 / 103433 B (98%)
[12:43:02.173] [MQTT] Chunk message #265 (1074 bytes)
[12:43:02.173] [CHUNK] ID=11 ChunkLenField=1073 ImgBytes=1071
[12:43:02.173] [ASSEMBLE] Chunk 11 - 103433 / 103433 B (100%)
[12:43:02.173] 
[ASSEMBLE] *** COMPLETE *** 103433 bytes 11 chunks
```

---

# Project Directory

```
EthernetCommOnPLBoard/

│
├── Transmitter/
│      Core/Src/ImageTransferThroughSIM
│
├── Receiver/
│      Core/Src/ImageReceive
│
├── Python/
│      receiver.py
│
├── Images/
│      received_Images
│
└── README.md
```

---

# Troubleshooting

## No Image Received

- Verify GSM connectivity.
- Verify MQTT connection.
- Confirm both devices use the same topic.

---

## Camera Not Responding

- Verify Ethernet cable.
- Verify static IP configuration.
- Check camera power.

---

## Corrupted Image

- Verify all chunks are received.
- Check UART communication.
- Confirm start/end markers are detected correctly.

---

## Python Does Not Receive Data

- Verify COM port.
- Verify baud rate.
- Ensure receiver board is transmitting over USB.

---

# Features

- Point-to-point Ethernet communication
- IP camera integration
- HTTP JPEG snapshot retrieval
- Image chunking
- MQTT communication over GSM
- DMA-based UART communication
- Reliable image reconstruction
- Automatic image saving
- Image reception timing
- Chunk count reporting

---

# Future Improvements

- CRC validation for each chunk
- Lost chunk retransmission
- Image compression optimization
- Multiple camera support
- MQTT QoS optimization
- OTA firmware updates
- Image sequence numbering
- Throughput and latency statistics
- Automatic reconnect on network failure