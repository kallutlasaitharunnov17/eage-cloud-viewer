from ultralytics import YOLO
import os
import cv2

# Load the custom trained Infrared YOLO model at the module level
MODELS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models")
MODEL_PATH = os.path.join(MODELS_DIR, "best.pt")
if not os.path.exists(MODEL_PATH):
    MODEL_PATH = os.path.join(MODELS_DIR, "yolov8n.pt")

model = YOLO(MODEL_PATH)

def run_infrared_detection(image_input, conf=0.40, iou=0.50):
    if isinstance(image_input, str):
        image = cv2.imread(image_input)
    else:
        image = image_input

    if image is None:
        return None, []

    # Run inference
    results = model.predict(source=image, conf=conf, iou=iou, verbose=False)

    if not results:
        return None, []

    # Get the plotted image (with bounding boxes)
    plotted_image = results[0].plot()

    # Extract results for DB / JSON display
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
