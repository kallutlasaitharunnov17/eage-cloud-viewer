"""
Main entry point for Scene Change Detection

This module provides command-line interface and example usage
for the scene change detection system.
"""

import argparse
import copy
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import cv2
import numpy as np

from .alignment import align_images
from .change_detector import detect_changes
from .region_extractor import extract_regions
from .decision_engine import analyze_scene_changes, DetectionStatus
from .visualization import visualize_scene_change
from .config import config


def load_image(image_path: str) -> np.ndarray:
    image = cv2.imread(image_path)
    if image is None:
        raise ValueError(f"Could not load image: {image_path}")
    return image


def run_scene_change_detection(reference_path: str, current_path: str,
                                config_override: dict = None,
                                reference_time: str = "08:00",
                                current_time: str = "16:00") -> dict:
    reference = load_image(reference_path)
    current = load_image(current_path)
    
    aligned_current, _ = align_images(reference, current, enabled=config.get('alignment.enabled', True))
    change_mask, change_score = detect_changes(reference, aligned_current)
    
    from .noise_filter import filter_noise
    change_mask = filter_noise(change_mask)
    
    regions = extract_regions(change_mask, change_score)
    
    # Run object detection on regions
    from ..object_detector import run_object_detection_on_regions
    detections = run_object_detection_on_regions(aligned_current, [r.to_dict() for r in regions])
    
    region_dicts = [r.to_dict() for r in regions]
    for r_dict in region_dicts:
        r_dict['detections'] = [d for d in detections if d.get('region_id') == r_dict.get('id')]
    
    results, summary = analyze_scene_changes(region_dicts, reference, aligned_current)
    
    annotated = visualize_scene_change(reference, aligned_current, change_mask, results, config.get_section('visualization'))
    
    # Generate report
    from datetime import datetime
    report = {
        'reference_time': reference_time,
        'current_time': current_time,
        'detected_changes': [r.to_dict() for r in results if r.status != DetectionStatus.NO_SCENE_CHANGE],
        'total_changes': summary['total_changes'],
        'new_objects': summary['new_objects_count'],
        'unknown_structures': summary['unknown_structures_count'],
        'overall_status': summary['overall_status'],
        'max_severity': summary['max_severity'],
        'alignment_applied': True
    }
    
    return {
        'reference_image': reference,
        'current_image': aligned_current,
        'change_mask': change_mask,
        'annotated_image': annotated,
        'detections': detections,
        'regions': regions,
        'results': results,
        'summary': summary,
        'report': report
    }


def detect_scene_changes(reference_image: np.ndarray, current_image: np.ndarray,
                         config_override: dict = None,
                         reference_time: str = "08:00",
                         current_time: str = "16:00",
                         reference_gps: tuple = None,
                         current_gps: tuple = None) -> dict:
    """
    Detect scene changes between two images.
    
    This is the main entry point for the scene change detection pipeline.
    """
    prev_config = None
    if config_override:
        prev_config = copy.deepcopy(config._config)
        for key, value in config_override.items():
            if hasattr(config, '_config') and key in config._config and isinstance(value, dict):
                config._config[key].update(value)

    try:
        aligned_current, _ = align_images(reference_image, current_image, 
                                           enabled=config.get('alignment.enabled', True))
        change_mask, change_score = detect_changes(reference_image, aligned_current)
        
        from .noise_filter import filter_noise
        change_mask = filter_noise(change_mask)
        
        regions = extract_regions(change_mask, change_score)
        
        from ..object_detector import run_object_detection_on_regions
        region_dicts = [r.to_dict() for r in regions]
        detections = run_object_detection_on_regions(aligned_current, region_dicts)
        
        for r_dict in region_dicts:
            r_dict['detections'] = [d for d in detections if d.get('region_id') == r_dict.get('id')]
        
        results, summary = analyze_scene_changes(region_dicts, reference_image, aligned_current)
        
        annotated = visualize_scene_change(reference_image, aligned_current, change_mask, results, config.get_section('visualization'))
    finally:
        if prev_config is not None:
            config._config = prev_config
    
    report = {
        'reference_time': reference_time,
        'current_time': current_time,
        'detected_changes': [r.to_dict() for r in results if r.status != DetectionStatus.NO_SCENE_CHANGE],
        'total_changes': summary['total_changes'],
        'new_objects': summary['new_objects_count'],
        'unknown_structures': summary['unknown_structures_count'],
        'overall_status': summary['overall_status'],
        'max_severity': summary['max_severity'],
        'alignment_applied': True
    }
    
    if reference_gps:
        report['reference_gps'] = {'lat': reference_gps[0], 'lon': reference_gps[1]}
    if current_gps:
        report['current_gps'] = {'lat': current_gps[0], 'lon': current_gps[1]}
    
    return {
        'reference_image': reference_image,
        'current_image': aligned_current,
        'change_mask': change_mask,
        'annotated_image': annotated,
        'detections': detections,
        'regions': regions,
        'results': results,
        'summary': summary,
        'report': report
    }


def demo_with_images(reference_path: str, current_path: str):
    """Run scene change detection on two images."""
    print(f"Loading reference: {reference_path}")
    print(f"Loading current: {current_path}")

    reference = load_image(reference_path)
    current = load_image(current_path)

    print(f"Reference shape: {reference.shape}")
    print(f"Current shape: {current.shape}")

    result = run_scene_change_detection(
        reference_path, current_path,
        reference_time="08:00",
        current_time="16:00"
    )

    print("\n=== DETECTION RESULTS ===")
    print(f"Total Changes: {result['summary']['total_changes']}")
    print(f"New Objects: {result['summary']['new_objects_count']}")
    print(f"Unknown Structures: {result['summary']['unknown_structures_count']}")
    print(f"Overall Status: {result['summary']['overall_status']}")
    print(f"Max Severity: {result['summary']['max_severity']}")

    print("\n=== DETECTED CHANGES ===")
    for change in result['report']['detected_changes']:
        print(f"  Status: {change['status']}")
        if change.get('object_class'):
            print(f"  Object: {change['object_class']} (conf: {change.get('confidence', 0):.2f})")
        print(f"  Severity: {change['severity']}")
        print(f"  BBox: {change.get('bbox')}")
        print()

    print("=== REPORT ===")
    import json
    print(json.dumps(result['report'], indent=2, default=str))

    cv2.imshow("Reference", result['reference_image'])
    cv2.imshow("Current (Aligned)", result['current_image'])
    cv2.imshow("Change Mask", result['change_mask'])
    cv2.imshow("Annotated", result['annotated_image'])
    cv2.waitKey(0)
    cv2.destroyAllWindows()

    return result


def demo_synthetic():
    """Create synthetic test images and run detection."""
    print("Creating synthetic test images...")

    ref = np.zeros((480, 640, 3), dtype=np.uint8)
    ref[:] = (100, 100, 100)
    cv2.rectangle(ref, (100, 100), (200, 200), (150, 150, 150), -1)
    cv2.putText(ref, "Reference Scene", (50, 50), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)

    curr = ref.copy()
    cv2.rectangle(curr, (300, 150), (400, 250), (50, 200, 50), -1)
    cv2.putText(curr, "Current Scene", (50, 50), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
    cv2.putText(curr, "NEW OBJECT", (310, 210), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)

    cv2.imwrite("test_reference.jpg", ref)
    cv2.imwrite("test_current.jpg", curr)

    print("Test images saved. Running detection...")
    result = run_scene_change_detection("test_reference.jpg", "test_current.jpg")

    print("\n=== RESULTS ===")
    print(f"Changes: {result['summary']['total_changes']}")
    print(f"Status: {result['summary']['overall_status']}")

    return result


def main():
    parser = argparse.ArgumentParser(description="Scene Change Detection")
    parser.add_argument("--reference", "-r", help="Reference image path")
    parser.add_argument("--current", "-c", help="Current image path")
    parser.add_argument("--demo", action="store_true", help="Run synthetic demo")
    parser.add_argument("--ref-time", default="08:00", help="Reference time")
    parser.add_argument("--curr-time", default="16:00", help="Current time")

    args = parser.parse_args()

    if args.demo:
        demo_synthetic()
    elif args.reference and args.current:
        demo_with_images(args.reference, args.current)
    else:
        parser.print_help()
        print("\nExample usage:")
        print("  python -m pipelines.object_detection.scene_change --demo")
        print("  python -m pipelines.object_detection.scene_change -r ref.jpg -c curr.jpg")


if __name__ == "__main__":
    main()