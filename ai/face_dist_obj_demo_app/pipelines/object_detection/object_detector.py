from ultralytics import YOLO
import os
import cv2
import numpy as np
from typing import List, Dict, Any, Optional, Tuple, Union


_APP_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
model = YOLO(os.path.join(_APP_ROOT, "models", "yolo12n.pt"))


def run_object_detection(image_input: Union[str, np.ndarray],
                          conf_threshold: float = 0.35,
                          iou_threshold: float = 0.45,
                          classes: Optional[List[int]] = None) -> Tuple[Optional[np.ndarray], List[Dict[str, Any]]]:
    """
    Run YOLO object detection on an image or image region.
    
    Args:
        image_input: Image path (str) or numpy array
        conf_threshold: Confidence threshold for detections
        iou_threshold: IoU threshold for NMS
        classes: Optional list of class IDs to filter
        
    Returns:
        Tuple of (annotated_image, detections_list)
    """
    if isinstance(image_input, str):
        image = cv2.imread(image_input)
    else:
        image = image_input

    if image is None:
        return None, []

    results = model.predict(
        source=image,
        conf=conf_threshold,
        iou=iou_threshold,
        classes=classes,
        verbose=False
    )

    if not results:
        return None, []

    plotted_image = results[0].plot()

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


def run_object_detection_on_regions(image: np.ndarray,
                                     regions: List[Any],
                                     conf_threshold: float = 0.35,
                                     iou_threshold: float = 0.45,
                                     padding: int = 10) -> List[Dict[str, Any]]:
    """
    Run object detection on specific regions of interest.
    
    Args:
        image: Full image as numpy array
        regions: List of region dicts or ChangedRegion objects with 'bbox' [x1, y1, x2, y2]
        conf_threshold: Confidence threshold
        iou_threshold: IoU threshold
        padding: Padding around region
        
    Returns:
        List of detections with region information
    """
    h, w = image.shape[:2]
    all_detections = []

    for i, region in enumerate(regions):
        # Support both dict and object with bbox attribute
        if hasattr(region, 'bbox'):
            bbox = region.bbox
        elif hasattr(region, 'get'):
            bbox = region.get('bbox', region.get('rect'))
        else:
            continue
        if bbox is None:
            continue

        x1, y1, x2, y2 = bbox
        x1 = max(0, x1 - padding)
        y1 = max(0, y1 - padding)
        x2 = min(w, x2 + padding)
        y2 = min(h, y2 + padding)

        if x2 <= x1 or y2 <= y1:
            continue

        crop = image[y1:y2, x1:x2]

        if crop.size == 0:
            continue

        _, detections = run_object_detection(crop, conf_threshold, iou_threshold)

        for det in detections:
            det_bbox = det['bbox']
            det['bbox'] = [
                det_bbox[0] + x1,
                det_bbox[1] + y1,
                det_bbox[2] + x1,
                det_bbox[3] + y1
            ]
            det['region_id'] = i
            det['region_bbox'] = bbox
            all_detections.append(det)

    return all_detections


def get_model() -> YOLO:
    """Get the YOLO model instance."""
    return model


def get_model_names() -> Dict[int, str]:
    """Get model class names."""
    return model.names