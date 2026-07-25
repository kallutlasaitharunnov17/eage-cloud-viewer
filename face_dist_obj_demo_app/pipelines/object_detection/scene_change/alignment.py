from abc import ABC, abstractmethod
from typing import Tuple, Optional, Dict, Any
import cv2
import numpy as np
from ..scene_change.config import config


class ImageAlignment(ABC):
    @abstractmethod
    def align(self, reference: np.ndarray, current: np.ndarray) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        """
        Align current image to reference image.
        
        Args:
            reference: Reference image (fixed camera view)
            current: Current image to align
            
        Returns:
            Tuple of (aligned_current_image, homography_matrix)
        """
        pass


class ORBHomographyAlignment(ImageAlignment):
    def __init__(self, alignment_config: Optional[Dict[str, Any]] = None):
        self.cfg = alignment_config or config.get_section('alignment')
        self.orb = cv2.ORB_create(
            nfeatures=self.cfg.get('orb_features', 5000),
            scaleFactor=self.cfg.get('orb_scale_factor', 1.2),
            nlevels=self.cfg.get('orb_n_levels', 8),
            edgeThreshold=self.cfg.get('orb_edge_threshold', 31),
            firstLevel=self.cfg.get('orb_first_level', 0),
            WTA_K=self.cfg.get('orb_wta_k', 2),
            scoreType=self.cfg.get('orb_score_type', 0),
            patchSize=self.cfg.get('orb_patch_size', 31),
            fastThreshold=self.cfg.get('orb_fast_threshold', 20)
        )
        self.matcher = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)

    def align(self, reference: np.ndarray, current: np.ndarray) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        ref_gray = cv2.cvtColor(reference, cv2.COLOR_BGR2GRAY) if len(reference.shape) == 3 else reference
        cur_gray = cv2.cvtColor(current, cv2.COLOR_BGR2GRAY) if len(current.shape) == 3 else current

        kp1, des1 = self.orb.detectAndCompute(ref_gray, None)
        kp2, des2 = self.orb.detectAndCompute(cur_gray, None)

        if des1 is None or des2 is None or len(des1) < 4 or len(des2) < 4:
            return current, None

        matches = self.matcher.match(des1, des2)
        matches = sorted(matches, key=lambda x: x.distance)

        good_matches = matches[:min(len(matches), 100)]

        if len(good_matches) < 4:
            return current, None

        src_pts = np.float32([kp1[m.queryIdx].pt for m in good_matches]).reshape(-1, 1, 2)
        dst_pts = np.float32([kp2[m.trainIdx].pt for m in good_matches]).reshape(-1, 1, 2)

        H, mask = cv2.findHomography(dst_pts, src_pts, cv2.RANSAC, 5.0)

        if H is None:
            return current, None

        h, w = reference.shape[:2]
        aligned = cv2.warpPerspective(current, H, (w, h))

        return aligned, H


class ECCAlignment(ImageAlignment):
    def __init__(self, alignment_config: Optional[Dict[str, Any]] = None):
        self.cfg = alignment_config or config.get_section('alignment')

    def align(self, reference: np.ndarray, current: np.ndarray) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        ref_gray = cv2.cvtColor(reference, cv2.COLOR_BGR2GRAY) if len(reference.shape) == 3 else reference
        cur_gray = cv2.cvtColor(current, cv2.COLOR_BGR2GRAY) if len(current.shape) == 3 else current

        ref_gray = cv2.GaussianBlur(ref_gray, (3, 3), 0)
        cur_gray = cv2.GaussianBlur(cur_gray, (3, 3), 0)

        warp_mode_str = self.cfg.get('ecc_warp_mode', 'MOTION_HOMOGRAPHY')
        warp_mode = getattr(cv2, warp_mode_str, cv2.MOTION_HOMOGRAPHY)

        if warp_mode == cv2.MOTION_HOMOGRAPHY:
            warp_matrix = np.eye(3, 3, dtype=np.float32)
        elif warp_mode == cv2.MOTION_AFFINE:
            warp_matrix = np.eye(2, 3, dtype=np.float32)
        elif warp_mode == cv2.MOTION_EUCLIDEAN:
            warp_matrix = np.eye(2, 3, dtype=np.float32)
        else:
            warp_matrix = np.eye(3, 3, dtype=np.float32)

        criteria = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT,
                    self.cfg.get('ecc_iterations', 50),
                    self.cfg.get('ecc_eps', 1e-6))

        try:
            cc, warp_matrix = cv2.findTransformECC(
                ref_gray, cur_gray, warp_matrix, warp_mode, criteria, None, 1
            )
        except cv2.error:
            return current, None

        if warp_mode == cv2.MOTION_HOMOGRAPHY:
            h, w = reference.shape[:2]
            aligned = cv2.warpPerspective(current, warp_matrix, (w, h),
                                          flags=cv2.INTER_LINEAR + cv2.WARP_INVERSE_MAP)
        else:
            h, w = reference.shape[:2]
            aligned = cv2.warpAffine(current, warp_matrix, (w, h),
                                     flags=cv2.INTER_LINEAR + cv2.WARP_INVERSE_MAP)

        return aligned, warp_matrix


class AlignmentFactory:
    _aligners: Dict[str, type] = {
        'orb_homography': ORBHomographyAlignment,
        'ecc': ECCAlignment,
    }

    @classmethod
    def register(cls, name: str, aligner_class: type):
        cls._aligners[name] = aligner_class

    @classmethod
    def create(cls, method: Optional[str] = None, alignment_config: Optional[Dict[str, Any]] = None) -> ImageAlignment:
        if method is None:
            cfg = alignment_config or config.get_section('alignment')
            method = cfg.get('method', 'orb_homography')

        aligner_class = cls._aligners.get(method)
        if aligner_class is None:
            raise ValueError(f"Unknown alignment method: {method}")

        return aligner_class(alignment_config)


def align_images(reference: np.ndarray, current: np.ndarray,
                 method: Optional[str] = None,
                 enabled: Optional[bool] = None) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    cfg = config.get_section('alignment')
    if enabled is None:
        enabled = cfg.get('enabled', True)

    if not enabled:
        return current, None

    aligner = AlignmentFactory.create(method, cfg)
    return aligner.align(reference, current)