# Walkthrough: Face & Object Distance Demo Application

This document provides step-by-step instructions on how to run, configure, and manage the Face Recognition, Pose Distance, and Object Detection demo application.

---

## 🏗️ System Architecture & Workflow

The application operates as a decoupled, real-time image processing pipeline:

```mermaid
graph TD
    A[Serial Camera / UART Source] -->|Raw Byte Stream| B(receive_image.py)
    B -->|Sanitizes & Saves JPEGs| C[Images/ Folder]
    D(streamlit run app.py) -->|Scans| C
    D -->|Inserts Unprocessed| E[(vision2.db SQLite Database)]
    D -->|Executes CV Pipeline| F[Computer Vision Engines]
    F -->|1. Face Recognition| G[face_results]
    F -->|2. Pose Distance| H[pose_results]
    F -->|3. Object Detection| I[object_results]
    G & H & I -->|Saves annotated images| J[results/ Folder]
    G & H & I -->|Logs Metadata| E
```

1. **Image Acquisition (`Image_decoder_with_GPS.py`)**: Runs in the workspace root, reads byte stream from a serial port (UART), extracts complete JPEG frames, sanitizes stream noise/overlap, and saves them to the root `Images/` folder.
2. **Vision Dashboard (`face_dist_obj_demo_app/app.py`)**: A Streamlit dashboard that monitors `../Images/` for new frames, inserts them into an SQLite database (`vision2.db`), and passes them through face, pose, and object pipelines, storing predictions/annotated images in SQLite and the `results/` folder.

---

## 📂 Project Directory Structure

```
eAge_AI_Applications/
│
├── receive_image.py            # Serial receiver script (runs in root)
├── Images/                     # Incoming raw images folder (created dynamically)
│
└── face_dist_obj_demo_app/     # Main processing application folder
    ├── app.py                  # Streamlit dashboard & pipeline orchestrator
    ├── requirements.txt        # Application package dependencies
    ├── reset_db.py             # Helper to clear/initialize SQLite database tables
    ├── serial_camera.py        # Alternative receiver script
    ├── vision2.db              # Active SQLite database
    ├── db/                     # DB utilities package
    │   └── db.py               # Database schemas & operations
    ├── pipelines/              # ML inference modules
    │   ├── face_recognition.py # MTCNN/FaceNet pipeline
    │   ├── pose_distance.py    # MediaPipe pose estimation & depth modeling
    │   └── object_detection.py # YOLO-based object detection engine
    ├── models/                 # Model files and weights storage
    └── results/                # Outputs containing annotated images
        ├── face/               # Recognized face images
        ├── distance/           # Pose distance marked images
        └── object/             # Object detection labeled images
```

---

## 🚀 Setup & Execution Guide

Follow these steps in sequence to run the demo.

### 📋 Prerequisites & Installation

Open your terminal, navigate to the `face_dist_obj_demo_app` directory, and install the required packages:

```bash
# Navigate to the application directory
cd face_dist_obj_demo_app

# Install all necessary python libraries
pip install -r requirements.txt
```

> [!NOTE]
> Dependencies include **Streamlit**, **OpenCV**, **MediaPipe**, **Ultralytics (YOLO)**, and **PySerial**. Ensure you have a stable Python environment (Python 3.8+ recommended).

---

### Step 1: Start Image Acquisition (`receive_image.py`)

This script receives images from your serial camera and writes them to the central `Images/` repository.

1. Open `receive_image.py` in the root folder.
2. Verify or update the serial config parameters inside the script:
   ```python
   # CONFIGURATION (Lines 8-14 of receive_image.py)
   PORT = "COM13"            # Port where your serial camera is connected
   BAUDRATE = 115200         # Baudrate matching your camera's transmission
   IMAGE_DIR = "Images"      # Directory where images will be saved
   ```
3. Run the receiver script from the **root directory** of the project:
   ```bash
   # Run from the workspace root (eAge_AI_Applications)
   python receive_image.py
   ```
4. **Expected Output**: The terminal will display messages indicating it is listening on your configured `COM` port. When the camera captures a frame, the script validates the JPEG structure, sanitizes overlaps, and saves it to `Images/image_YYYYMMDD_HHMMSS_XXXX.jpg`.

---

### Step 2: Start the Vision Dashboard (`app.py`)

The Streamlit dashboard scans the incoming directory, processes the images, displays the pipeline steps, and updates the local database.

1. Open a new terminal window.
2. Navigate to the app folder:
   ```bash
   cd face_dist_obj_demo_app
   ```
3. Run the Streamlit application:
   ```bash
   streamlit run app.py
   ```
4. **Expected Behavior**: 
   - Streamlit will launch the web application in your default browser (usually at `http://localhost:8501`).
   - The application automatically points to `../Images` to scan for raw frames.
   - For every new image detected:
     1. It registers the image in `vision2.db` under the state `'NEW'`.
     2. It updates state to `'PROCESSING'` and triggers the Computer Vision pipelines.
     3. It displays the annotated results of **Face Recognition**, **Pose Distance Estimation**, and **Object Detection** inline.
     4. Saves the results locally under `results/` and updates the database state to `'DONE'`.
   - The dashboard auto-refreshes every **3 seconds** (configurable via `REFRESH_INTERVAL` inside `app.py`) to process any newly received images from `receive_image.py`.

---

## 🧹 Database Administration (Optional)

If you want to clear the database records (e.g. to start a clean session or wipe previous run statistics), use the reset script:

```bash
# Navigate to the app directory
cd face_dist_obj_demo_app

# Run the database reset script
python reset_db.py
```

This clears the metadata tables in `vision2.db` but does **not** delete the raw image files in `Images/` or processed images inside `results/`.

---

## 🐳 Running with Docker

You can build and run the vision dashboard inside a Docker container. This isolates all ML packages and dependencies (like PyTorch, MediaPipe, InsightFace, YOLO) from your local system.

### 📋 Prerequisites

1. **Install Docker Desktop**: If you haven't already, install Docker Desktop on your system.
2. **Start Docker Desktop**: Open the **Docker Desktop** application and make sure the engine is fully running (the status indicator in the bottom-left should be green).
   > [!WARNING]
   > If Docker Desktop is not running, you will get the following connection error when running any docker command:
   > `error during connect: ... open //./pipe/dockerDesktopLinuxEngine: The system cannot find the file specified.`

### 1. Build the Docker Image

1. Open your terminal/cmd.
2. Navigate to the `face_dist_obj_demo_app` folder (where the `Dockerfile` is located):
   ```bash
   cd face_dist_obj_demo_app
   ```
3. Run the build command (be sure to include the trailing dot `.` which represents the current directory):
   ```bash
   docker build -t vision-dashboard:latest .
   ```

> [!NOTE]
> The build process installs all C++ dependencies and pre-downloads the InsightFace model weights (`buffalo_l`) so they don't block or lag on the first execution. This might take a few minutes depending on your internet connection.

### 2. Run the Container

Since the Streamlit application needs to monitor the `Images/` folder for new inputs and output results, you should mount volumes from your host machine to the container so that:
- Images added by `receive_image.py` on the host are visible inside the container.
- Processing results (face, distance, objects) are written back to your host filesystem.
- Database records (`vision2.db`) persist across runs.

Run the container using the appropriate command below depending on your shell. These commands assume you are running them from inside the `face_dist_obj_demo_app` directory:

#### 💻 Windows Command Prompt (cmd.exe):
```cmd
docker run -d ^
  -p 8501:8501 ^
  -v "%cd%\..\Images:/app/Images" ^
  -v "%cd%\results:/app/results" ^
  -v "%cd%\vision2.db:/app/vision2.db" ^
  --name vision-dashboard-app ^
  vision-dashboard:latest
```

#### 🟦 Windows PowerShell:
```powershell
docker run -d `
  -p 8501:8501 `
  -v "${PWD}/../Images:/app/Images" `
  -v "${PWD}/results:/app/results" `
  -v "${PWD}/vision2.db:/app/vision2.db" `
  --name vision-dashboard-app `
  vision-dashboard:latest
```

#### 🐧 Linux / macOS:
```bash
docker run -d \
  -p 8501:8501 \
  -v "$(pwd)/../Images:/app/Images" \
  -v "$(pwd)/results:/app/results" \
  -v "$(pwd)/vision2.db:/app/vision2.db" \
  --name vision-dashboard-app \
  vision-dashboard:latest
```

### 3. Access the Dashboard

Once started, open your browser and navigate to:
[http://localhost:8501](http://localhost:8501)

---

## ⚡ One-Click Startup (Using Batch File)

To make it easier to run the application on other Windows systems, a batch script `run_app.bat` has been provided in the `face_dist_obj_demo_app` directory.

This script automatically:
1. Verifies if **Python** is installed on the host system.
2. Creates an isolated Python virtual environment (`.venv`) if one does not already exist.
3. Activates the virtual environment.
4. Upgrades `pip` and installs/updates all required packages from `requirements.txt`.
5. Starts the Streamlit dashboard (`app.py`).

### How to use `run_app.bat`:
1. Double-click the `run_app.bat` file in the `face_dist_obj_demo_app` folder, or run it from the command prompt:
   ```cmd
   run_app.bat
   ```
2. The launcher will set up everything and start the Streamlit server automatically. Your browser will open the application at `http://localhost:8501`.

---

## 📷 Alternative Image Acquisition (Using `serial_camera.py`)

If you want to receive images directly using the alternative receiver script `serial_camera.py` (which runs from inside the `face_dist_obj_demo_app` folder instead of the root `receive_image.py`), follow these steps:

1. Open `face_dist_obj_demo_app/serial_camera.py` and verify or update the configuration details (starting at Line 7):
   ```python
   # CONFIG
   PORT = "COM9"          # Port where your serial camera is connected (e.g. COM9)
   BAUDRATE = 115200      # Baudrate matching your camera's transmission
   IMAGE_DIR = "Images"   # Directory where images will be saved (relative to the script)
   ```
2. Activate your virtual environment and run the script inside the `face_dist_obj_demo_app` folder:
   ```bash
   # Make sure you are in the face_dist_obj_demo_app directory
   cd face_dist_obj_demo_app
   
   # Run the receiver script
   python serial_camera.py
   ```
3. **Expected Behavior**: The receiver script will open the serial port and listen for incoming JPEG frames. When a frame is received, it will validate it, trim any overlap/noise using the stream sanitizer, and save the frame to `face_dist_obj_demo_app/Images/image_YYYYMMDD_HHMMSS_XXXX.jpg`.
4. The Streamlit dashboard (`app.py`) will automatically scan this folder and process the incoming images in real-time.

