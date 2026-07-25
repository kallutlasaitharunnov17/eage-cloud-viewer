"""
Object Detection Package for Defense Surveillance

Provides YOLO-based object detection with scene change detection capabilities.
"""

from .object_detector import run_object_detection, run_object_detection_on_regions, get_model, get_model_names

__all__ = [
    'run_object_detection',
    'run_object_detection_on_regions',
    'get_model',
    'get_model_names'
]