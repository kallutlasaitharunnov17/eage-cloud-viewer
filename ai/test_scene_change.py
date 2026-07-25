"""
Test script for Scene Change Detection module.
Run this to verify the implementation works correctly.
"""

import cv2
import numpy as np
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'face_dist_obj_demo_app'))

from pipelines.object_detection.scene_change import (
    run_scene_change_detection,
    align_images,
    detect_changes,
    extract_regions,
    analyze_scene_changes,
    visualize_scene_change,
    config
)


def create_synthetic_test_images():
    """Create synthetic test images for verification."""
    print("Creating synthetic test images...")

    ref = np.zeros((480, 640, 3), dtype=np.uint8)
    ref[:] = (100, 100, 100)
    cv2.rectangle(ref, (100, 100), (200, 200), (150, 150, 150), -1)
    cv2.rectangle(ref, (400, 300), (500, 380), (120, 120, 120), -1)
    cv2.putText(ref, "Reference Scene - 08:00", (50, 50), 
                cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)

    curr = ref.copy()
    cv2.rectangle(curr, (300, 150), (400, 250), (50, 200, 50), -1)
    cv2.putText(curr, "NEW VEHICLE", (310, 210), 
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    cv2.putText(curr, "Current Scene - 16:00", (50, 450), 
                cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)

    cv2.imwrite("test_reference.jpg", ref)
    cv2.imwrite("test_current.jpg", curr)
    print("Test images saved: test_reference.jpg, test_current.jpg")
    
    return ref, curr


def test_alignment():
    """Test image alignment module."""
    print("\n=== Testing Alignment Module ===")
    ref, curr = create_synthetic_test_images()
    
    aligned, H = align_images(ref, curr)
    print(f"Alignment matrix: {H is not None}")
    if H is not None:
        print(f"Homography shape: {H.shape}")
    return aligned, H


def test_change_detection():
    """Test change detection module."""
    print("\n=== Testing Change Detection Module ===")
    ref, curr = create_synthetic_test_images()
    
    aligned, _ = align_images(ref, curr)
    mask, score = detect_changes(ref, aligned)
    print(f"Change mask shape: {mask.shape}")
    print(f"Change score range: {score.min():.3f} - {score.max():.3f}")
    print(f"Changed pixels: {np.sum(mask > 0)}")
    return mask, score


def test_region_extraction():
    """Test region extraction module."""
    print("\n=== Testing Region Extraction Module ===")
    ref, curr = create_synthetic_test_images()
    
    aligned, _ = align_images(ref, curr)
    mask, score = detect_changes(ref, aligned)
    regions = extract_regions(mask, score)
    
    print(f"Extracted {len(regions)} regions")
    for i, r in enumerate(regions):
        print(f"  Region {i}: bbox={r.bbox}, area={r.area}, centroid={r.centroid}, conf={r.confidence:.3f}")
    return regions


def test_decision_engine():
    """Test decision engine module."""
    print("\n=== Testing Decision Engine Module ===")
    ref, curr = create_synthetic_test_images()
    
    aligned, _ = align_images(ref, curr)
    mask, score = detect_changes(ref, aligned)
    regions = extract_regions(mask, score)
    
    region_dicts = [r.to_dict() for r in regions]
    results, summary = analyze_scene_changes(region_dicts, ref, curr)
    
    print(f"Detection results: {len(results)}")
    for r in results:
        print(f"  Status: {r.status.value}, Severity: {r.severity.value}")
        if r.object_class:
            print(f"  Object: {r.object_class} (conf: {r.confidence:.3f})")
    print(f"Summary: {summary}")
    return results, summary


def test_full_pipeline():
    """Test the full scene change detection pipeline."""
    print("\n=== Testing Full Pipeline ===")
    
    ref, curr = create_synthetic_test_images()
    cv2.imwrite("test_reference.jpg", ref)
    cv2.imwrite("test_current.jpg", curr)
    
    result = run_scene_change_detection(
        "test_reference.jpg",
        "test_current.jpg",
        reference_time="08:00",
        current_time="16:00"
    )
    
    print(f"Pipeline completed successfully!")
    print(f"Reference image shape: {result['reference_image'].shape}")
    print(f"Current image shape: {result['current_image'].shape}")
    print(f"Change mask shape: {result['change_mask'].shape}")
    print(f"Annotated image shape: {result['annotated_image'].shape}")
    print(f"Summary: {result['summary']}")
    
    cv2.imwrite("result_change_mask.jpg", result['change_mask'])
    cv2.imwrite("result_annotated.jpg", result['annotated_image'])
    print("Output images saved: result_change_mask.jpg, result_annotated.jpg")
    
    return result


def test_config():
    """Test configuration loading."""
    print("\n=== Testing Configuration ===")
    print(f"Alignment enabled: {config.get('alignment.enabled')}")
    print(f"Alignment method: {config.get('alignment.method')}")
    print(f"SSIM threshold: {config.get('change_detection.ssim_threshold')}")
    print(f"Min change area: {config.get('noise_filtering.min_change_area')}")
    print(f"Min region area: {config.get('region_extraction.min_area')}")
    print(f"YOLO conf threshold: {config.get('decision_engine.yolo_confidence_threshold')}")
    print(f"Unknown structure enabled: {config.get('decision_engine.enable_unknown_structure')}")


def main():
    """Run all tests."""
    print("=" * 60)
    print("SCENE CHANGE DETECTION - MODULE TESTS")
    print("=" * 60)
    
    try:
        test_config()
        test_alignment()
        test_change_detection()
        test_region_extraction()
        test_decision_engine()
        test_full_pipeline()
        
        print("\n" + "=" * 60)
        print("ALL TESTS PASSED!")
        print("=" * 60)
        
    except Exception as e:
        print(f"\nTEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == "__main__":
    sys.exit(main())