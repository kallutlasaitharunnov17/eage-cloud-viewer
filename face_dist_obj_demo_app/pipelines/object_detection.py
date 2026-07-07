from ultralytics import YOLO
import os
import cv2

# Load the YOLO model at the module level
model = YOLO("models/yolo12n.pt")

def run_object_detection(image_input):
    if isinstance(image_input, str):
        image = cv2.imread(image_input)
    else:
        image = image_input

    # Run inference
    results = model(image)

    if not results:
        return None, []

    # Get the plotted image (with bounding boxes)
    plotted_image = results[0].plot()

    # 🔹 Extract results for DB
    detections = []
    for r in results:
        if hasattr(r, 'boxes') and r.boxes is not None:
            for box in r.boxes:
                cls_id = int(box.cls[0]) if hasattr(box.cls, "__len__") else int(box.cls)
                detections.append({
                    "class": model.names.get(cls_id, f"Unknown({cls_id})"),
                    "conf": float(box.conf[0]) if hasattr(box.conf, "__len__") else float(box.conf),
                    "bbox": box.xyxy[0].tolist()
                })

    return plotted_image, detections
