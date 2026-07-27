import streamlit as st
import os
import time
import sys
import json
import cv2
import numpy as np

# Ensure the current directory is in sys.path
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

from pipelines.face_recognition import recognize_faces_in_image
from pipelines.pose_distance import process_image
from pipelines.object_detection import run_object_detection
from pipelines.infrared_detection import run_infrared_detection
from pipelines.object_detection.scene_change import detect_scene_changes

REPO_ROOT = os.path.dirname(current_dir)
IMAGES_DIR = os.path.join(REPO_ROOT, "received_images")
PROCESSED_FILE = os.path.join(current_dir, "processed_images.json")

REFRESH_INTERVAL = 3  # seconds


def load_processed():
    if not os.path.exists(PROCESSED_FILE):
        return set()
    try:
        with open(PROCESSED_FILE, "r", encoding="utf-8") as fh:
            return set(json.load(fh))
    except (json.JSONDecodeError, OSError):
        return set()


def save_processed(processed):
    with open(PROCESSED_FILE, "w", encoding="utf-8") as fh:
        json.dump(sorted(processed), fh, indent=2)


def load_gps_for_image(image_path):
    sidecar = os.path.splitext(image_path)[0] + ".json"
    if not os.path.exists(sidecar):
        return 0.0, 0.0
    try:
        with open(sidecar, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return float(data.get("latitude", 0.0)), float(data.get("longitude", 0.0))
    except (json.JSONDecodeError, OSError, TypeError, ValueError):
        return 0.0, 0.0


def discover_new_images():
    if not os.path.isdir(IMAGES_DIR):
        return []

    processed = load_processed()
    new_images = []

    for name in sorted(os.listdir(IMAGES_DIR)):
        if not name.lower().endswith((".jpg", ".jpeg")):
            continue
        if name in processed:
            continue
        new_images.append(os.path.join(IMAGES_DIR, name))

    return new_images


st.set_page_config(layout="centered")
st.title("Vision Dashboard – Auto Processing Mode")
st.caption(f"Watching: `{IMAGES_DIR}`")

new_images = discover_new_images()

st.subheader("Incoming Images")

if not new_images:
    st.info("Waiting for new images...")
else:
    processed = load_processed()

    for image_path in new_images:
        filename = os.path.basename(image_path)
        latitude, longitude = load_gps_for_image(image_path)

        st.markdown("---")
        st.subheader(f"Processing: {filename}")
        st.write(
            f"**GPS Coordinates:** Latitude: `{latitude:.8f}`, "
            f"Longitude: `{longitude:.8f}`"
        )

        try:
            image_np = cv2.imread(image_path)

            if image_np is None:
                st.error("Failed to decode image data.")
                processed.add(filename)
                save_processed(processed)
                continue

            # -------- Face Recognition --------
            st.markdown("### 🧑 Face Recognition")
            img_face, face_results = recognize_faces_in_image(image_np)

            structured_face_results = {
                "latitude": latitude,
                "longitude": longitude,
                "faces": face_results,
            }

            if img_face is not None:
                st.image(img_face, channels="BGR")
            if face_results:
                st.json(structured_face_results)
            else:
                st.info("No faces detected")

            # -------- Pose Distance --------
            st.markdown("### 🧍 Pose Distance Estimation")
            img_pose, distances = process_image(image_np)

            structured_distances = {
                "latitude": latitude,
                "longitude": longitude,
                "distances": distances,
            }

            if img_pose is not None:
                st.image(img_pose, channels="BGR")
            if distances:
                st.json(structured_distances)
                st.write([
                    f"Person {i + 1}: {d / 100:.2f} m" if d else f"Person {i + 1}: N/A"
                    for i, d in enumerate(distances)
                ])
            else:
                st.info("No people detected")

            # -------- Object Detection --------
            st.markdown("### 📦 Object Detection")
            img_obj, obj_results = run_object_detection(image_np)

            structured_obj_results = {
                "latitude": latitude,
                "longitude": longitude,
                "objects": obj_results,
            }

            if img_obj is not None:
                st.image(img_obj, channels="BGR")
                if obj_results:
                    st.json(structured_obj_results)
            else:
                st.info("No objects detected")

            # -------- Infrared / Thermal Detection --------
            st.markdown("### 🔥 Infrared / Thermal Object Detection")
            img_ir, ir_results = run_infrared_detection(image_np)

            structured_ir_results = {
                "latitude": latitude,
                "longitude": longitude,
                "infrared_objects": ir_results,
            }

            if img_ir is not None:
                st.image(img_ir, channels="BGR")
                if ir_results:
                    st.json(structured_ir_results)
                else:
                    st.info("No infrared targets detected")
            else:
                st.info("Infrared detection failed")

            processed.add(filename)
            save_processed(processed)

        except Exception as e:
            processed.add(filename)
            save_processed(processed)
            st.error(f"Processing failed: {e}")

# ------------------ Auto Refresh Loop ------------------
time.sleep(REFRESH_INTERVAL)
st.rerun()
