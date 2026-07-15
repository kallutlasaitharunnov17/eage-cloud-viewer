
import streamlit as st
import os
import time
import sys
import cv2
import numpy as np

# Ensure the current directory is in sys.path
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

from pipelines.face_recognition import recognize_faces_in_image
from pipelines.pose_distance import process_image
from pipelines.object_detection import run_object_detection

from db.db import (
    init_db,
    insert_input_image,
    get_new_images,
    mark_processing,
    mark_done,
    mark_failed,
    insert_face_result,
    insert_pose_result,
    insert_object_result
)

# ------------------ Initialize Database ------------------
init_db()

REFRESH_INTERVAL = 3  # seconds

st.set_page_config(layout="centered")
st.title("Vision Dashboard – Auto Processing Mode")

# Fetch NEW images from DB
new_images = get_new_images()

st.subheader("Incoming Images")

if not new_images:
    st.info("Waiting for new images...")
else:
    for image_id, filename, image_path, image_bytes, latitude, longitude in new_images:
        st.markdown("---")
        st.subheader(f"Processing: {filename}")
        st.write(f"**GPS Coordinates:** Latitude: `{latitude:.8f}`, Longitude: `{longitude:.8f}`")

        # mark PROCESSING
        mark_processing(image_id)

        try:
            # Decode image from database bytes
            if image_bytes is not None:
                image_np = cv2.imdecode(np.frombuffer(image_bytes, np.uint8), cv2.IMREAD_COLOR)
            elif image_path and os.path.exists(image_path):
                image_np = cv2.imread(image_path)
            else:
                st.error("No image data available.")
                mark_failed(image_id)
                continue

            if image_np is None:
                st.error("Failed to decode image data.")
                mark_failed(image_id)
                continue

            # -------- Face Recognition --------
            st.markdown("### 🧑 Face Recognition")
            img_face, face_results = recognize_faces_in_image(image_np)

            structured_face_results = {
                "latitude": latitude if latitude is not None else 0.0,
                "longitude": longitude if longitude is not None else 0.0,
                "faces": face_results
            }

            if img_face is not None:
                st.image(img_face, channels="BGR")
                success, encoded_img = cv2.imencode('.jpg', img_face)
                img_face_bytes = encoded_img.tobytes() if success else None
                insert_face_result(image_id, None, face_results, output_image_bytes=img_face_bytes, latitude=latitude, longitude=longitude)
            if face_results:
                st.json(structured_face_results)
            else:
                st.info("No faces detected")

            # -------- Pose Distance --------
            st.markdown("### 🧍 Pose Distance Estimation")
            img_pose, distances = process_image(image_np)

            structured_distances = {
                "latitude": latitude if latitude is not None else 0.0,
                "longitude": longitude if longitude is not None else 0.0,
                "distances": distances
            }

            if img_pose is not None:
                st.image(img_pose, channels="BGR")
                success, encoded_img = cv2.imencode('.jpg', img_pose)
                img_pose_bytes = encoded_img.tobytes() if success else None
                insert_pose_result(image_id, None, len(distances), distances, output_image_bytes=img_pose_bytes, latitude=latitude, longitude=longitude)
            if distances:
                st.json(structured_distances)
                st.write([
                    f"Person {i+1}: {d/100:.2f} m" if d else f"Person {i+1}: N/A"
                    for i, d in enumerate(distances)
                ])
            else:
                st.info("No people detected")

            # -------- Object Detection --------
            st.markdown("### 📦 Object Detection")
            img_obj, obj_results = run_object_detection(image_np)

            structured_obj_results = {
                "latitude": latitude if latitude is not None else 0.0,
                "longitude": longitude if longitude is not None else 0.0,
                "objects": obj_results
            }

            if img_obj is not None:
                st.image(img_obj, channels="BGR")
                success, encoded_img = cv2.imencode('.jpg', img_obj)
                img_obj_bytes = encoded_img.tobytes() if success else None
                insert_object_result(image_id, None, len(obj_results), obj_results, output_image_bytes=img_obj_bytes, latitude=latitude, longitude=longitude)
                if obj_results:
                    st.json(structured_obj_results)
            else:
                st.info("No objects detected")

            # mark DONE
            mark_done(image_id)

        except Exception as e:
            mark_failed(image_id)
            st.error(f"Processing failed: {e}")

# ------------------ Auto Refresh Loop ------------------
time.sleep(REFRESH_INTERVAL)
st.rerun()
