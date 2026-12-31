from typing import List, Dict, Any, Optional, Tuple
import cv2
import numpy as np
from .decision_engine import DetectionResult, DetectionStatus


class SceneChangeVisualizer:
    def __init__(self, vis_config: Optional[Dict[str, Any]] = None):
        self.cfg = vis_config or {}
        self.known_color = tuple(self.cfg.get('known_color', self.cfg.get('known_object_color', (0, 255, 0))))
        self.unknown_color = tuple(self.cfg.get('unknown_color', self.cfg.get('unknown_structure_color', (0, 0, 255))))
        self.change_mask_alpha = self.cfg.get('change_mask_alpha', 0.3)
        self.text_scale = self.cfg.get('text_scale', self.cfg.get('font_scale', 0.6))
        self.text_thickness = self.cfg.get('text_thickness', self.cfg.get('font_thickness', 2))
        self.box_thickness = self.cfg.get('box_thickness', 2)
        self.show_change_mask = self.cfg.get('show_change_mask', self.cfg.get('save_change_mask', True))
        self.show_confidence = self.cfg.get('show_confidence', True)

    def draw_results(self, current_image: np.ndarray,
                     change_mask: Optional[np.ndarray],
                     results: List[DetectionResult],
                     reference_image: Optional[np.ndarray] = None) -> np.ndarray:
        output = current_image.copy()

        if self.show_change_mask and change_mask is not None:
            output = self._overlay_change_mask(output, change_mask)

        for result in results:
            if result.status == DetectionStatus.NO_SCENE_CHANGE:
                continue
            output = self._draw_detection(output, result)

        return output

    def _overlay_change_mask(self, image: np.ndarray, change_mask: np.ndarray) -> np.ndarray:
        if change_mask.dtype != np.uint8:
            change_mask = (change_mask * 255).astype(np.uint8)

        colored_mask = np.zeros_like(image)
        colored_mask[change_mask > 0] = (0, 255, 255)

        return cv2.addWeighted(image, 1 - self.change_mask_alpha, colored_mask, self.change_mask_alpha, 0)

    def _draw_detection(self, image: np.ndarray, result: DetectionResult) -> np.ndarray:
        if result.bbox is None:
            return image

        x1, y1, x2, y2 = result.bbox

        if result.status == DetectionStatus.NEW_OBJECT_DETECTED:
            color = self.known_color
            label = result.object_class or "Known Object"
        elif result.status == DetectionStatus.UNKNOWN_STRUCTURE:
            color = self.unknown_color
            label = "Unknown Structure"
        else:
            return image

        cv2.rectangle(image, (x1, y1), (x2, y2), color, self.box_thickness)

        text_parts = [label]
        if self.show_confidence and result.confidence is not None:
            text_parts.append(f"{result.confidence:.2f}")
        if result.severity:
            text_parts.append(f"[{result.severity.value}]")

        text = " ".join(text_parts)

        (text_w, text_h), baseline = cv2.getTextSize(
            text, cv2.FONT_HERSHEY_SIMPLEX, self.text_scale, self.text_thickness
        )

        cv2.rectangle(image, (x1, y1 - text_h - baseline - 5), (x1 + text_w, y1), color, -1)
        cv2.putText(image, text, (x1, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, 
                    self.text_scale, (0, 0, 0), self.text_thickness)

        return image

    def create_comparison_grid(self, reference: np.ndarray, current: np.ndarray,
                                change_mask: np.ndarray, annotated: np.ndarray,
                                layout: Tuple[int, int] = (2, 2)) -> np.ndarray:
        h, w = reference.shape[:2]
        
        ref_resized = cv2.resize(reference, (w, h))
        cur_resized = cv2.resize(current, (w, h))
        mask_u8 = (change_mask > 0).astype(np.uint8) * 255
        mask_resized = cv2.resize(mask_u8, (w, h))
        ann_resized = cv2.resize(annotated, (w, h))

        mask_colored = cv2.cvtColor(mask_resized, cv2.COLOR_GRAY2BGR)

        top_row = np.hstack([ref_resized, cur_resized])
        bottom_row = np.hstack([mask_colored, ann_resized])

        grid = np.vstack([top_row, bottom_row])

        labels = ["Reference", "Current", "Change Mask", "Annotated"]
        for i, label in enumerate(labels):
            row = i // 2
            col = i % 2
            y = row * h + 30
            x = col * w + 10
            cv2.putText(grid, label, (x, y), cv2.FONT_HERSHEY_SIMPLEX, 
                       0.8, (255, 255, 255), 2)

        return grid


def visualize_scene_change(reference: np.ndarray, current: np.ndarray,
                           change_mask: np.ndarray, results: List[DetectionResult],
                           vis_config: Optional[Dict[str, Any]] = None) -> np.ndarray:
    visualizer = SceneChangeVisualizer(vis_config)
    annotated = visualizer.draw_results(current, change_mask, results, reference)
    grid = visualizer.create_comparison_grid(reference, current, change_mask, annotated)
    return grid


def draw_detections(image: np.ndarray, results: List[DetectionResult],
                    config: Optional[Dict[str, Any]] = None) -> np.ndarray:
    visualizer = SceneChangeVisualizer(config)
    return visualizer.draw_results(image, None, results)