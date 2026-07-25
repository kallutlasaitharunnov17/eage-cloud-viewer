from abc import ABC, abstractmethod
from typing import Tuple, Optional, Dict, Any
import cv2
import numpy as np
from skimage.metrics import structural_similarity as ssim
from .config import config


class ChangeDetector(ABC):
    @abstractmethod
    def detect(self, reference: np.ndarray, current: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """
        Detect changes between reference and current images.
        
        Args:
            reference: Aligned reference image
            current: Aligned current image
            
        Returns:
            Tuple of (binary_change_mask, change_score_map)
        """
        pass


class SSIMChangeDetector(ChangeDetector):
    def __init__(self, detector_config: Optional[Dict[str, Any]] = None):
        self.cfg = detector_config or config.get_section('change_detection')
        self.ssim_threshold = self.cfg.get('ssim_threshold', 0.85)
        self.diff_threshold = self.cfg.get('diff_threshold', 30)
        self.gaussian_ksize = self.cfg.get('gaussian_blur_ksize', 3)

    def detect(self, reference: np.ndarray, current: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        ref_gray = cv2.cvtColor(reference, cv2.COLOR_BGR2GRAY) if len(reference.shape) == 3 else reference
        cur_gray = cv2.cvtColor(current, cv2.COLOR_BGR2GRAY) if len(current.shape) == 3 else current

        if self.gaussian_ksize > 1:
            ref_gray = cv2.GaussianBlur(ref_gray, (self.gaussian_ksize, self.gaussian_ksize), 0)
            cur_gray = cv2.GaussianBlur(cur_gray, (self.gaussian_ksize, self.gaussian_ksize), 0)

        score_map = np.zeros_like(ref_gray, dtype=np.float32)
        h, w = ref_gray.shape

        win_size = min(7, min(h, w) // 2 * 2 + 1)
        if win_size < 3:
            win_size = 3

        ssim_map = np.zeros_like(ref_gray, dtype=np.float32)
        
        try:
            score, full_ssim = ssim(ref_gray, cur_gray, full=True, win_size=win_size, data_range=255)
            ssim_map = full_ssim
        except ValueError:
            score = ssim(ref_gray, cur_gray, win_size=win_size, data_range=255)
            ssim_map = np.full_like(ref_gray, score, dtype=np.float32)

        change_score = 1.0 - ssim_map
        binary_mask = (change_score > (1.0 - self.ssim_threshold)).astype(np.uint8) * 255

        diff = cv2.absdiff(ref_gray, cur_gray)
        _, diff_mask = cv2.threshold(diff, self.diff_threshold, 255, cv2.THRESH_BINARY)

        combined_mask = cv2.bitwise_or(binary_mask, diff_mask)

        return combined_mask, change_score


class AbsoluteDifferenceDetector(ChangeDetector):
    def __init__(self, detector_config: Optional[Dict[str, Any]] = None):
        self.cfg = detector_config or config.get_section('change_detection')
        self.diff_threshold = self.cfg.get('diff_threshold', 30)
        self.gaussian_ksize = self.cfg.get('gaussian_blur_ksize', 3)

    def detect(self, reference: np.ndarray, current: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        ref_gray = cv2.cvtColor(reference, cv2.COLOR_BGR2GRAY) if len(reference.shape) == 3 else reference
        cur_gray = cv2.cvtColor(current, cv2.COLOR_BGR2GRAY) if len(current.shape) == 3 else current

        if self.gaussian_ksize > 1:
            ref_gray = cv2.GaussianBlur(ref_gray, (self.gaussian_ksize, self.gaussian_ksize), 0)
            cur_gray = cv2.GaussianBlur(cur_gray, (self.gaussian_ksize, self.gaussian_ksize), 0)

        diff = cv2.absdiff(ref_gray, cur_gray)
        _, binary_mask = cv2.threshold(diff, self.diff_threshold, 255, cv2.THRESH_BINARY)

        change_score = diff.astype(np.float32) / 255.0

        return binary_mask, change_score


class HybridChangeDetector(ChangeDetector):
    def __init__(self, detector_config: Optional[Dict[str, Any]] = None):
        self.cfg = detector_config or config.get_section('change_detection')
        self.ssim_detector = SSIMChangeDetector(detector_config)
        self.diff_detector = AbsoluteDifferenceDetector(detector_config)
        self.weight_ssim = self.cfg.get('hybrid_weight_ssim', 0.6)
        self.weight_diff = self.cfg.get('hybrid_weight_diff', 0.4)

    def detect(self, reference: np.ndarray, current: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        ssim_mask, ssim_score = self.ssim_detector.detect(reference, current)
        diff_mask, diff_score = self.diff_detector.detect(reference, current)

        combined_score = (self.weight_ssim * ssim_score + 
                         self.weight_diff * diff_score)
        
        combined_mask = cv2.bitwise_or(ssim_mask, diff_mask)

        threshold = self.cfg.get('hybrid_threshold', 0.3)
        _, final_mask = cv2.threshold(
            (combined_score * 255).astype(np.uint8), 
            int(threshold * 255), 
            255, 
            cv2.THRESH_BINARY
        )

        return final_mask, combined_score


class ChangeDetectorFactory:
    _detectors: Dict[str, type] = {
        'ssim': SSIMChangeDetector,
        'absdiff': AbsoluteDifferenceDetector,
        'hybrid': HybridChangeDetector,
    }

    @classmethod
    def register(cls, name: str, detector_class: type):
        cls._detectors[name] = detector_class

    @classmethod
    def create(cls, method: Optional[str] = None, detector_config: Optional[Dict[str, Any]] = None) -> ChangeDetector:
        cfg = detector_config or config.get_section('change_detection')
        if method is None:
            method = cfg.get('method', 'ssim')

        detector_class = cls._detectors.get(method)
        if detector_class is None:
            raise ValueError(f"Unknown change detection method: {method}")

        return detector_class(detector_config)


def detect_changes(reference: np.ndarray, current: np.ndarray,
                   method: Optional[str] = None) -> Tuple[np.ndarray, np.ndarray]:
    detector = ChangeDetectorFactory.create(method)
    return detector.detect(reference, current)