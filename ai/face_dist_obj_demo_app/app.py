# import streamlit as st
# import os
# import time
# import sys
# import json
# import cv2
# import numpy as np
# from datetime import datetime

# # Ensure the current directory is in sys.path
# current_dir = os.path.dirname(os.path.abspath(__file__))
# if current_dir not in sys.path:
#     sys.path.insert(0, current_dir)

# from pipelines.face_recognition import recognize_faces_in_image
# from pipelines.pose_distance import process_image
# from pipelines.object_detection import run_object_detection
# from pipelines.infrared_detection import run_infrared_detection
# from pipelines.object_detection.scene_change import detect_scene_changes

# from db.db import (
#     init_db,
#     insert_received_image,
#     get_new_images,
#     mark_processing,
#     mark_done,
#     mark_failed,
#     insert_face_result,
#     insert_pose_result,
#     insert_object_result,
#     insert_infrared_result,
#     insert_scene_change_result,
#     insert_result_image,
#     insert_result_log,
#     insert_processing_event,
#     get_image_by_id,
#     get_result_images,
#     get_stats,
# )

# REPO_ROOT = os.path.dirname(current_dir)
# IMAGES_DIR = "database (ai/vision2.db)"

# REFRESH_INTERVAL = 3  # seconds


# def image_bytes_from_path(image_path):
#     """Read image file as bytes."""
#     try:
#         with open(image_path, "rb") as f:
#             return f.read()
#     except OSError:
#         return None


# def image_bytes_from_array(image_np):
#     """Convert numpy image array to JPEG bytes."""
#     try:
#         _, buf = cv2.imencode(".jpg", image_np)
#         return buf.tobytes()
#     except Exception:
#         return None


# def discover_new_images_from_db():
#     """Get new images from the database."""
#     rows = get_new_images()
#     return rows


# def render_db_results(active_image_id=None):
#     """Render only the currently active image and its pipeline outputs."""
#     st.subheader("Latest Processed Results")
#     if active_image_id is None:
#         st.info("No active image to display yet.")
#         return

#     image_row = get_image_by_id(active_image_id)
#     if not image_row:
#         st.info("The current image is no longer available in the database.")
#         return

#     image_id, filename, source, path, data, latitude, longitude, gps_accuracy, status = image_row
#     result_rows = get_result_images(image_id)
#     if not result_rows:
#         st.info("The current image is stored, but no pipeline results have been written yet.")
#         return

#     st.markdown("---")
#     st.write(f"**{filename}**")
#     st.caption(f"Source: {source} | Status: {status}")

#     for result_row in result_rows:
#         result_id, input_image_id, pipeline, output_image_path, output_image_bytes, result_json, result_status, created_at = result_row
#         st.markdown(f"### {pipeline.replace('_', ' ').title()}")
#         if output_image_bytes:
#             st.image(output_image_bytes, caption=pipeline, use_container_width=True)
#         if result_json:
#             try:
#                 parsed = json.loads(result_json)
#             except (TypeError, json.JSONDecodeError):
#                 parsed = result_json
#             st.json(parsed)


# def process_image_with_db(image_row):
#     """Process a single image row from the DB and store results."""
#     image_id, filename, source, path, data, latitude, longitude, gps_accuracy = image_row
#     image_np = None

#     # Decode image from DB BLOB or file path
#     if data is not None:
#         nparr = np.frombuffer(data, dtype=np.uint8)
#         image_np = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
#     elif path and os.path.exists(path):
#         image_np = cv2.imread(path)

#     if image_np is None:
#         mark_failed(image_id, "Failed to decode image data")
#         insert_result_log("app", "ERROR", f"Failed to decode image: {filename}")
#         insert_processing_event(image_id, "app", "failed", {"reason": "decode_failed"})
#         return False

#     insert_processing_event(image_id, "app", "started", {"pipeline": "all"})

#     try:
#         # -------- Face Recognition --------
#         insert_processing_event(image_id, "face_recognition", "started")
#         img_face, face_results = recognize_faces_in_image(image_np)
#         structured_face_results = {
#             "latitude": latitude,
#             "longitude": longitude,
#             "faces": face_results,
#         }
#         face_img_bytes = image_bytes_from_array(img_face) if img_face is not None else None
#         insert_face_result(
#             image_id, None, face_results, status="SUCCESS",
#             output_image_bytes=face_img_bytes, latitude=latitude, longitude=longitude
#         )
#         insert_result_image(image_id, "face", output_image_bytes=face_img_bytes, result_json=structured_face_results)
#         insert_processing_event(image_id, "face_recognition", "completed", {"faces_detected": len(face_results)})
#         insert_result_log("face_recognition", "INFO", f"Detected {len(face_results)} face(s) in {filename}")

#         # -------- Pose Distance --------
#         insert_processing_event(image_id, "pose_distance", "started")
#         img_pose, distances = process_image(image_np)
#         structured_distances = {
#             "latitude": latitude,
#             "longitude": longitude,
#             "distances": distances,
#         }
#         pose_img_bytes = image_bytes_from_array(img_pose) if img_pose is not None else None
#         insert_pose_result(
#             image_id, None, len(distances), distances, status="SUCCESS",
#             output_image_bytes=pose_img_bytes, latitude=latitude, longitude=longitude
#         )
#         insert_result_image(image_id, "pose", output_image_bytes=pose_img_bytes, result_json=structured_distances)
#         insert_processing_event(image_id, "pose_distance", "completed", {"persons_detected": len(distances)})
#         insert_result_log("pose_distance", "INFO", f"Detected {len(distances)} person(s) in {filename}")

#         # -------- Object Detection --------
#         insert_processing_event(image_id, "object_detection", "started")
#         img_obj, obj_results = run_object_detection(image_np)
#         structured_obj_results = {
#             "latitude": latitude,
#             "longitude": longitude,
#             "objects": obj_results,
#         }
#         obj_img_bytes = image_bytes_from_array(img_obj) if img_obj is not None else None
#         insert_object_result(
#             image_id, None, len(obj_results), obj_results, status="SUCCESS",
#             output_image_bytes=obj_img_bytes, latitude=latitude, longitude=longitude
#         )
#         insert_result_image(image_id, "object", output_image_bytes=obj_img_bytes, result_json=structured_obj_results)
#         insert_processing_event(image_id, "object_detection", "completed", {"objects_detected": len(obj_results)})
#         insert_result_log("object_detection", "INFO", f"Detected {len(obj_results)} object(s) in {filename}")

#         # -------- Infrared / Thermal Detection --------
#         insert_processing_event(image_id, "infrared_detection", "started")
#         img_ir, ir_results = run_infrared_detection(image_np)
#         structured_ir_results = {
#             "latitude": latitude,
#             "longitude": longitude,
#             "infrared_objects": ir_results,
#         }
#         ir_img_bytes = image_bytes_from_array(img_ir) if img_ir is not None else None
#         insert_infrared_result(
#             image_id, None, len(ir_results), ir_results, status="SUCCESS",
#             output_image_bytes=ir_img_bytes, latitude=latitude, longitude=longitude
#         )
#         insert_result_image(image_id, "infrared", output_image_bytes=ir_img_bytes, result_json=structured_ir_results)
#         insert_processing_event(image_id, "infrared_detection", "completed", {"infrared_targets": len(ir_results)})
#         insert_result_log("infrared_detection", "INFO", f"Detected {len(ir_results)} infrared target(s) in {filename}")

#         # -------- Scene Change Detection --------
#         insert_processing_event(image_id, "scene_change", "started")
#         try:
#             scene_result = detect_scene_changes(image_np, image_np, latitude, longitude)
#             scene_change_score = scene_result.get("summary", {}).get("total_changes", 0)
#             scene_detected_changes = scene_result.get("summary", {}).get("detected_changes", 0)
#             scene_img_bytes = image_bytes_from_array(scene_result.get("annotated_image")) if scene_result.get("annotated_image") is not None else None
#             insert_scene_change_result(
#                 image_id, None, scene_change_score, scene_detected_changes, scene_result,
#                 status="SUCCESS", output_image_bytes=scene_img_bytes, latitude=latitude, longitude=longitude
#             )
#             insert_result_image(image_id, "scene_change", output_image_bytes=scene_img_bytes, result_json=scene_result)
#             insert_processing_event(image_id, "scene_change", "completed", {"changes": scene_change_score})
#             insert_result_log("scene_change", "INFO", f"Scene change score: {scene_change_score} in {filename}")
#         except Exception as scene_err:
#             insert_processing_event(image_id, "scene_change", "failed", {"error": str(scene_err)})
#             insert_result_log("scene_change", "ERROR", f"Scene change detection failed for {filename}: {scene_err}")

#         mark_done(image_id)
#         insert_processing_event(image_id, "app", "completed")
#         insert_result_log("app", "INFO", f"Successfully processed {filename}")
#         return True

#     except Exception as e:
#         mark_failed(image_id, str(e))
#         insert_processing_event(image_id, "app", "failed", {"error": str(e)})
#         insert_result_log("app", "ERROR", f"Processing failed for {filename}: {e}")
#         return False


# st.set_page_config(layout="centered")
# st.title("Vision Dashboard – Auto Processing Mode")
# st.caption(f"Watching: {IMAGES_DIR} (DB-backed)")

# # Initialize DB schema before any queries are made
# init_db()

# # Display DB stats
# stats = get_stats()
# st.sidebar.title("Database Stats")
# st.sidebar.metric("Total Images", stats["total_images"])
# st.sidebar.metric("New Images", stats["new_images"])
# st.sidebar.metric("Processing", stats["processing_images"])
# st.sidebar.metric("Done", stats["done_images"])
# st.sidebar.metric("Failed", stats["failed_images"])
# st.sidebar.metric("Result Images", stats["total_result_images"])
# st.sidebar.metric("Log Entries", stats["total_log_entries"])

# new_images = discover_new_images_from_db()
# active_image_id = None

# st.subheader("Incoming Images")

# if not new_images:
#     st.info("Waiting for new images...")
# else:
#     row = new_images[0]
#     image_id, filename, source, path, data, latitude, longitude, gps_accuracy = row
#     active_image_id = image_id
#     st.markdown("---")
#     st.subheader(f"Processing: {filename}")
#     st.write(
#         f"**Source:** `{source}` | "
#         f"**GPS Coordinates:** Latitude: `{latitude:.8f}`, Longitude: `{longitude:.8f}`"
#     )

#     success = process_image_with_db(row)

#     if success:
#         st.success(f"Successfully processed {filename}")
#     else:
#         st.error(f"Failed to process {filename}")

# render_db_results(active_image_id)

# # ------------------ Auto Refresh Loop ------------------
# time.sleep(REFRESH_INTERVAL)
# st.rerun()



import streamlit as st
import os
import time
import sys
import json
# Cloud viewer mode: route before importing OpenCV or any AI models.
# The existing AI application below remains unchanged for local usage.
import runpy
from pathlib import Path

_repo_root = Path(__file__).resolve().parents[2]
_on_community_cloud = Path(__file__).resolve().as_posix().startswith("/mount/src/")
_app_mode = os.environ.get(
    "EAGE_APP_MODE",
    "viewer" if _on_community_cloud else "ai",
).strip().lower()

if _app_mode == "viewer":
    _viewer_path = _repo_root / "viewer.py"
    if not _viewer_path.is_file():
        st.error("Cloud viewer file not found at the repository root.")
        st.stop()

    if str(_repo_root) not in sys.path:
        sys.path.insert(0, str(_repo_root))

    # Reuse the existing authenticated viewer and its MQTT / storage modes.
    runpy.run_path(str(_viewer_path), run_name="__main__")
    st.stop()

# Local AI mode: retain the original imports and processing functions.
import cv2
import numpy as np
from datetime import datetime

# Ensure the current directory is in sys.path
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

from pipelines.face_recognition import recognize_faces_in_image
from pipelines.pose_distance import process_image
from pipelines.object_detection import run_object_detection
from pipelines.infrared_detection import run_infrared_detection
from pipelines.object_detection.scene_change import detect_scene_changes

from db.db import (
    init_db,
    insert_received_image,
    get_new_images,
    mark_processing,
    mark_done,
    mark_failed,
    insert_face_result,
    insert_pose_result,
    insert_object_result,
    insert_infrared_result,
    insert_scene_change_result,
    insert_result_image,
    insert_result_log,
    insert_processing_event,
    get_image_by_id,
    get_result_images,
    get_stats,
)

REPO_ROOT = os.path.dirname(current_dir)
IMAGES_DIR = "database (ai/vision2.db)"

REFRESH_INTERVAL = 3  # seconds


def image_bytes_from_path(image_path):
    """Read image file as bytes."""
    try:
        with open(image_path, "rb") as f:
            return f.read()
    except OSError:
        return None


def image_bytes_from_array(image_np):
    """Convert numpy image array to JPEG bytes."""
    try:
        _, buf = cv2.imencode(".jpg", image_np)
        return buf.tobytes()
    except Exception:
        return None


def discover_new_images_from_db():
    """Get new images from the database."""
    rows = get_new_images()
    return rows


def render_db_results(active_image_id=None):
    """Render only the currently active image and its pipeline outputs."""
    st.subheader("Latest Processed Results")
    if active_image_id is None:
        st.info("No active image to display yet.")
        return

    image_row = get_image_by_id(active_image_id)
    if not image_row:
        st.info("The current image is no longer available in the database.")
        return

    image_id, filename, source, path, data, latitude, longitude, gps_accuracy, status = image_row
    result_rows = get_result_images(image_id)
    if not result_rows:
        st.info("The current image is stored, but no pipeline results have been written yet.")
        return

    st.markdown("---")
    st.write(f"**{filename}**")
    st.caption(f"Source: {source} | Status: {status}")

    for result_row in result_rows:
        result_id, input_image_id, pipeline, output_image_path, output_image_bytes, result_json, result_status, created_at = result_row
        st.markdown(f"### {pipeline.replace('_', ' ').title()}")
        if output_image_bytes:
            st.image(output_image_bytes, caption=pipeline, use_container_width=True)
        if result_json:
            try:
                parsed = json.loads(result_json)
            except (TypeError, json.JSONDecodeError):
                parsed = result_json
            st.json(parsed)


def process_image_with_db(image_row):
    """Process a single image row from the DB and store results."""
    image_id, filename, source, path, data, latitude, longitude, gps_accuracy = image_row
    image_np = None

    # Decode image from DB BLOB or file path
    if data is not None:
        nparr = np.frombuffer(data, dtype=np.uint8)
        image_np = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    elif path and os.path.exists(path):
        image_np = cv2.imread(path)

    if image_np is None:
        mark_failed(image_id, "Failed to decode image data")
        insert_result_log("app", "ERROR", f"Failed to decode image: {filename}")
        insert_processing_event(image_id, "app", "failed", {"reason": "decode_failed"})
        return False

    insert_processing_event(image_id, "app", "started", {"pipeline": "all"})

    try:
        # -------- Face Recognition --------
        insert_processing_event(image_id, "face_recognition", "started")
        img_face, face_results = recognize_faces_in_image(image_np)
        structured_face_results = {
            "latitude": latitude,
            "longitude": longitude,
            "faces": face_results,
        }
        face_img_bytes = image_bytes_from_array(img_face) if img_face is not None else None
        insert_face_result(
            image_id, None, face_results, status="SUCCESS",
            output_image_bytes=face_img_bytes, latitude=latitude, longitude=longitude
        )
        insert_result_image(image_id, "face", output_image_bytes=face_img_bytes, result_json=structured_face_results)
        insert_processing_event(image_id, "face_recognition", "completed", {"faces_detected": len(face_results)})
        insert_result_log("face_recognition", "INFO", f"Detected {len(face_results)} face(s) in {filename}")

        # -------- Pose Distance --------
        insert_processing_event(image_id, "pose_distance", "started")
        img_pose, distances = process_image(image_np)
        structured_distances = {
            "latitude": latitude,
            "longitude": longitude,
            "distances": distances,
        }
        pose_img_bytes = image_bytes_from_array(img_pose) if img_pose is not None else None
        insert_pose_result(
            image_id, None, len(distances), distances, status="SUCCESS",
            output_image_bytes=pose_img_bytes, latitude=latitude, longitude=longitude
        )
        insert_result_image(image_id, "pose", output_image_bytes=pose_img_bytes, result_json=structured_distances)
        insert_processing_event(image_id, "pose_distance", "completed", {"persons_detected": len(distances)})
        insert_result_log("pose_distance", "INFO", f"Detected {len(distances)} person(s) in {filename}")

        # -------- Object Detection --------
        insert_processing_event(image_id, "object_detection", "started")
        img_obj, obj_results = run_object_detection(image_np)
        structured_obj_results = {
            "latitude": latitude,
            "longitude": longitude,
            "objects": obj_results,
        }
        obj_img_bytes = image_bytes_from_array(img_obj) if img_obj is not None else None
        insert_object_result(
            image_id, None, len(obj_results), obj_results, status="SUCCESS",
            output_image_bytes=obj_img_bytes, latitude=latitude, longitude=longitude
        )
        insert_result_image(image_id, "object", output_image_bytes=obj_img_bytes, result_json=structured_obj_results)
        insert_processing_event(image_id, "object_detection", "completed", {"objects_detected": len(obj_results)})
        insert_result_log("object_detection", "INFO", f"Detected {len(obj_results)} object(s) in {filename}")

        # -------- Infrared / Thermal Detection --------
        insert_processing_event(image_id, "infrared_detection", "started")
        img_ir, ir_results = run_infrared_detection(image_np)
        structured_ir_results = {
            "latitude": latitude,
            "longitude": longitude,
            "infrared_objects": ir_results,
        }
        ir_img_bytes = image_bytes_from_array(img_ir) if img_ir is not None else None
        insert_infrared_result(
            image_id, None, len(ir_results), ir_results, status="SUCCESS",
            output_image_bytes=ir_img_bytes, latitude=latitude, longitude=longitude
        )
        insert_result_image(image_id, "infrared", output_image_bytes=ir_img_bytes, result_json=structured_ir_results)
        insert_processing_event(image_id, "infrared_detection", "completed", {"infrared_targets": len(ir_results)})
        insert_result_log("infrared_detection", "INFO", f"Detected {len(ir_results)} infrared target(s) in {filename}")

        # -------- Scene Change Detection --------
        insert_processing_event(image_id, "scene_change", "started")
        try:
            scene_result = detect_scene_changes(image_np, image_np, latitude, longitude)
            scene_change_score = scene_result.get("summary", {}).get("total_changes", 0)
            scene_detected_changes = scene_result.get("summary", {}).get("detected_changes", 0)
            scene_img_bytes = image_bytes_from_array(scene_result.get("annotated_image")) if scene_result.get("annotated_image") is not None else None
            insert_scene_change_result(
                image_id, None, scene_change_score, scene_detected_changes, scene_result,
                status="SUCCESS", output_image_bytes=scene_img_bytes, latitude=latitude, longitude=longitude
            )
            insert_result_image(image_id, "scene_change", output_image_bytes=scene_img_bytes, result_json=scene_result)
            insert_processing_event(image_id, "scene_change", "completed", {"changes": scene_change_score})
            insert_result_log("scene_change", "INFO", f"Scene change score: {scene_change_score} in {filename}")
        except Exception as scene_err:
            insert_processing_event(image_id, "scene_change", "failed", {"error": str(scene_err)})
            insert_result_log("scene_change", "ERROR", f"Scene change detection failed for {filename}: {scene_err}")

        mark_done(image_id)
        insert_processing_event(image_id, "app", "completed")
        insert_result_log("app", "INFO", f"Successfully processed {filename}")
        return True

    except Exception as e:
        mark_failed(image_id, str(e))
        insert_processing_event(image_id, "app", "failed", {"error": str(e)})
        insert_result_log("app", "ERROR", f"Processing failed for {filename}: {e}")
        return False


st.set_page_config(layout="centered")
st.title("Vision Dashboard – Auto Processing Mode")
st.caption(f"Watching: {IMAGES_DIR} (DB-backed)")

# Initialize DB schema before any queries are made
init_db()

# Display DB stats
stats = get_stats()
st.sidebar.title("Database Stats")
st.sidebar.metric("Total Images", stats["total_images"])
st.sidebar.metric("New Images", stats["new_images"])
st.sidebar.metric("Processing", stats["processing_images"])
st.sidebar.metric("Done", stats["done_images"])
st.sidebar.metric("Failed", stats["failed_images"])
st.sidebar.metric("Result Images", stats["total_result_images"])
st.sidebar.metric("Log Entries", stats["total_log_entries"])

new_images = discover_new_images_from_db()
active_image_id = None

st.subheader("Incoming Images")

if not new_images:
    st.info("Waiting for new images...")
else:
    row = new_images[0]
    image_id, filename, source, path, data, latitude, longitude, gps_accuracy = row
    active_image_id = image_id
    st.markdown("---")
    st.subheader(f"Processing: {filename}")
    st.write(
        f"**Source:** `{source}` | "
        f"**GPS Coordinates:** Latitude: `{latitude:.8f}`, Longitude: `{longitude:.8f}`"
    )

    success = process_image_with_db(row)

    if success:
        st.success(f"Successfully processed {filename}")
    else:
        st.error(f"Failed to process {filename}")

render_db_results(active_image_id)

# ------------------ Auto Refresh Loop ------------------
time.sleep(REFRESH_INTERVAL)
st.rerun()

st.rerun()
