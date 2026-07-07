# eAge Surveillance Defence System

An end-to-end IoT and AI-driven surveillance system. The application receives image streams via a cellular modem connected to an STM32 board, routes the data to a host PC over UART, parses frames in-memory, logs them into an SQLite database, and runs three real-time Computer Vision pipelines (Face Recognition, Pose Distance Estimation, and Object Detection) without writing any temporary files to disk.

---

## 🏗️ System Architecture Flow

```
[Cellular Network / MQTT Broker]
             │
             ▼ (eSIM / SIM)
┌───────────────────────────────────────┐
│ PART 1: HARDWARE SYSTEM               │
│ STM32F767VITX Board + EC200U Modem    │
└───────────────────────────────────────┘
             │
             ▼ (UART1 to USB COM Port)
┌───────────────────────────────────────┐
│ PART 2: AI APPLICATION                │
│ Python Serial Decoder (image_decode)  │
│                  │                    │
│                  ▼                    │
│        [(vision2.db BLOBs)]           │
│                  │                    │
│                  ▼                    │
│ Streamlit UI Dashboard + CV Pipelines │
└───────────────────────────────────────┘
```

---

## 🔌 Part 1: Hardware System

The hardware components handle wireless network connectivity, cellular communication, and transferring data to the host PC.

### 📦 Hardware Stack
*   **MCU Board**: STM32F767VITX development board running **ThreadX / NetXDuo RTOS**.
*   **Cellular Modem**: Quectel EC200U (LTE/SIM/eSIM) interface connected to STM32 UART3.
*   **PC Interface**: USB-to-UART bridge connected to STM32 UART1 for data redirection.

### 🚀 How to Run & Test (Hardware)
1.  **Open Project**: Import the `EthernetCommOnPLBoard/` project into **STM32CubeIDE**.
2.  **Configuration**: Verify the MQTT broker hostname and APN configurations inside `Core/Src/main.c`.
3.  **Build**: Click **Build** (hammer icon) in STM32CubeIDE to compile the project.
4.  **Flash**: Connect your ST-LINK debug probe and click **Run / Debug** to load the program onto the board.
5.  **Connect to PC**: Connect the UART1 pins on the STM32 board to the host PC using a USB-to-UART bridge (set bridge to 115200 baud).
6.  **Test**: Open a serial monitor (e.g., PuTTY or Tera Term) on the PC's COM port. You should see raw incoming MQTT frames redirection when the board begins cellular communication.

---

## 🧠 Part 2: AI Application & Dashboard

The AI application processes incoming streams in-memory, saves logs/images in SQLite, and displays results on a Streamlit dashboard.

### 📦 Software Stack
*   **Web Dashboard**: Streamlit (Python 3.8+).
*   **In-Memory DB**: SQLite (`vision2.db`) storing raw image and results `BLOB`s.
*   **CV Libraries**: OpenCV, FAISS, Ultralytics YOLOv8/YOLO12.

### 🚀 How to Run & Test (AI Application)

#### 1. Setup Dependencies
From a terminal, install the dependencies:
```bash
cd face_dist_obj_demo_app
pip install -r requirements.txt
```

#### 2. Reset Database Schema
Initialize/recreate the SQLite database tables:
```bash
python reset_db.py
```

#### 3. Run the Serial Receiver
Run the listener script from the project root. Make sure to set the correct `PORT` (e.g., COM6) matching your hardware's COM port in `image_decode.py`:
```bash
# Run from project root
python image_decode.py
```

#### 4. Run the Streamlit Dashboard
Launch the dashboard web server:
```bash
# From face_dist_obj_demo_app directory
streamlit run app.py
```
Open [http://localhost:8501](http://localhost:8501) in your browser to view the processed stream.

#### 5. Verify & Run Test Script
You can simulate the hardware transmission and test the pipeline end-to-end without physical hardware by running the verification script:
```bash
python C:\Users\sanga\.gemini\antigravity-ide\brain\772be22a-c925-4830-9281-f7d8b50f8d0e\scratch\test_pipeline.py
```
This reads a sample image, inserts it as a `BLOB` into SQLite, triggers the AI pipelines, updates status, and prints the result sizes to confirm zero disk output.
