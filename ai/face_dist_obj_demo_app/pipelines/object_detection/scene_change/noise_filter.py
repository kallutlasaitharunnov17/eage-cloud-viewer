from typing import Optional, Dict, Any, Tuple, List
import cv2
import numpy as np
from .config import config


class NoiseFilter:
    def __init__(self, filter_config: Optional[Dict[str, Any]] = None):
        self.cfg = filter_config or config.get_section('noise_filtering')
        self.kernel_size = self.cfg.get('morph_kernel_size', 5)
        self.iterations = self.cfg.get('morph_iterations', 2)
        self.min_area = self.cfg.get('min_change_area', 500)
        self.max_area = self.cfg.get('max_change_area', 500000)
        self.shadow_threshold = self.cfg.get('shadow_threshold', 40)
        self.lighting_compensation = self.cfg.get('lighting_compensation', True)

    def filter(self, binary_mask: np.ndarray, 
               reference: Optional[np.ndarray] = None,
               current: Optional[np.ndarray] = None) -> np.ndarray:
        if binary_mask.dtype != np.uint8:
            binary_mask = (binary_mask * 255).astype(np.uint8)

        mask = binary_mask.copy()

        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (self.kernel_size, self.kernel_size))

        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=self.iterations)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=self.iterations)

        mask = self._filter_by_area(mask)

        if self.lighting_compensation and reference is not None and current is not None:
            mask = self._remove_shadows(mask, reference, current)

        return mask

    def _filter_by_area(self, mask: np.ndarray) -> np.ndarray:
        num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(mask, connectivity=8)
        
        filtered = np.zeros_like(mask)
        for i in range(1, num_labels):
            area = stats[i, cv2.CC_STAT_AREA]
            if self.min_area <= area <= self.max_area:
                filtered[labels == i] = 255
                
        return filtered

    def _remove_shadows(self, mask: np.ndarray, 
                        reference: np.ndarray, 
                        current: np.ndarray) -> np.ndarray:
        ref_gray = cv2.cvtColor(reference, cv2.COLOR_BGR2GRAY) if len(reference.shape) == 3 else reference
        cur_gray = cv2.cvtColor(current, cv2.COLOR_BGR2GRAY) if len(current.shape) == 3 else current

        diff = cv2.absdiff(ref_gray, cur_gray)
        _, shadow_mask = cv2.threshold(diff, self.shadow_threshold, 255, cv2.THRESH_BINARY)

        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        shadow_mask = cv2.dilate(shadow_mask, kernel, iterations=1)

        mask = cv2.bitwise_and(mask, cv2.bitwise_not(shadow_mask))

        return mask


def filter_noise(binary_mask: np.ndarray, 
                 reference: Optional[np.ndarray] = None,
                 current: Optional[np.ndarray] = None,
                 filter_config: Optional[Dict[str, Any]] = None) -> np.ndarray:
    filter_obj = NoiseFilter(filter_config)
    return filter_obj.filter(binary_mask, reference, current)