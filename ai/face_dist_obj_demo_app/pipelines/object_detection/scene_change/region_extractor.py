from typing import List, Dict, Any, Optional, Tuple
import cv2
import numpy as np
from dataclasses import dataclass, field
from .config import config


@dataclass
class ChangedRegion:
    bbox: Tuple[int, int, int, int]
    area: int
    centroid: Tuple[int, int]
    mask: np.ndarray
    confidence: float = 1.0
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def x1(self) -> int:
        return self.bbox[0]

    @property
    def y1(self) -> int:
        return self.bbox[1]

    @property
    def x2(self) -> int:
        return self.bbox[2]

    @property
    def y2(self) -> int:
        return self.bbox[3]

    @property
    def width(self) -> int:
        return self.x2 - self.x1

    @property
    def height(self) -> int:
        return self.y2 - self.y1

    def to_dict(self) -> Dict[str, Any]:
        return {
            'bbox': self.bbox,
            'area': self.area,
            'centroid': self.centroid,
            'confidence': self.confidence,
            'metadata': self.metadata
        }


class RegionExtractor:
    def __init__(self, extractor_config: Optional[Dict[str, Any]] = None):
        self.cfg = extractor_config or config.get_section('region_extraction')
        self.min_area = self.cfg.get('min_area', 500)
        self.max_area = self.cfg.get('max_area', 500000)
        self.expand_pixels = self.cfg.get('padding', self.cfg.get('expand_pixels', 10))
        self.merge_overlapping = self.cfg.get('merge_overlapping', True)
        self.iou_threshold = self.cfg.get('merge_iou_threshold', self.cfg.get('iou_threshold', 0.3))

    def extract(self, binary_mask: np.ndarray, 
                change_score: Optional[np.ndarray] = None) -> List[ChangedRegion]:
        if binary_mask.dtype != np.uint8:
            binary_mask = (binary_mask * 255).astype(np.uint8)

        num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(
            binary_mask, connectivity=8
        )

        regions = []
        for i in range(1, num_labels):
            area = stats[i, cv2.CC_STAT_AREA]
            if area < self.min_area or area > self.max_area:
                continue

            x = stats[i, cv2.CC_STAT_LEFT]
            y = stats[i, cv2.CC_STAT_TOP]
            w = stats[i, cv2.CC_STAT_WIDTH]
            h = stats[i, cv2.CC_STAT_HEIGHT]

            x1 = max(0, x - self.expand_pixels)
            y1 = max(0, y - self.expand_pixels)
            x2 = min(binary_mask.shape[1], x + w + self.expand_pixels)
            y2 = min(binary_mask.shape[0], y + h + self.expand_pixels)

            centroid = (int(centroids[i][0]), int(centroids[i][1]))

            region_mask = (labels == i).astype(np.uint8) * 255

            confidence = 1.0
            if change_score is not None:
                region_score = change_score[y:y+h, x:x+w]
                if region_score.size > 0:
                    confidence = float(np.mean(region_score))

            region = ChangedRegion(
                bbox=(x1, y1, x2, y2),
                area=area,
                centroid=centroid,
                mask=region_mask,
                confidence=confidence
            )
            regions.append(region)

        if self.merge_overlapping and len(regions) > 1:
            regions = self._merge_overlapping_regions(regions)

        return regions

    def _merge_overlapping_regions(self, regions: List[ChangedRegion]) -> List[ChangedRegion]:
        if len(regions) <= 1:
            return regions

        boxes = np.array([r.bbox for r in regions], dtype=np.float32)
        areas = np.array([r.area for r in regions])

        x1 = boxes[:, 0]
        y1 = boxes[:, 1]
        x2 = boxes[:, 2]
        y2 = boxes[:, 3]

        xx1 = np.maximum(x1[:, np.newaxis], x1[np.newaxis, :])
        yy1 = np.maximum(y1[:, np.newaxis], y1[np.newaxis, :])
        xx2 = np.minimum(x2[:, np.newaxis], x2[np.newaxis, :])
        yy2 = np.minimum(y2[:, np.newaxis], y2[np.newaxis, :])

        w = np.maximum(0, xx2 - xx1)
        h = np.maximum(0, yy2 - yy1)
        inter = w * h

        iou = inter / (areas[:, np.newaxis] + areas[np.newaxis, :] - inter + 1e-6)

        merged = []
        used = np.zeros(len(regions), dtype=bool)

        for i in range(len(regions)):
            if used[i]:
                continue

            group = [i]
            used[i] = True

            for j in range(i + 1, len(regions)):
                if not used[j] and iou[i, j] > self.iou_threshold:
                    group.append(j)
                    used[j] = True

            if len(group) == 1:
                merged.append(regions[group[0]])
            else:
                merged_region = self._merge_region_group([regions[k] for k in group])
                merged.append(merged_region)

        return merged

    def _merge_region_group(self, group: List[ChangedRegion]) -> ChangedRegion:
        all_x1 = min(r.x1 for r in group)
        all_y1 = min(r.y1 for r in group)
        all_x2 = max(r.x2 for r in group)
        all_y2 = max(r.y2 for r in group)
        
        total_area = sum(r.area for r in group)
        
        combined_mask = np.zeros_like(group[0].mask)
        for r in group:
            combined_mask = cv2.bitwise_or(combined_mask, r.mask)

        avg_confidence = np.mean([r.confidence for r in group])

        return ChangedRegion(
            bbox=(all_x1, all_y1, all_x2, all_y2),
            area=total_area,
            centroid=((all_x1 + all_x2) // 2, (all_y1 + all_y2) // 2),
            mask=combined_mask,
            confidence=avg_confidence
        )


def extract_regions(binary_mask: np.ndarray, 
                    change_score: Optional[np.ndarray] = None,
                    extractor_config: Optional[Dict[str, Any]] = None) -> List[ChangedRegion]:
    extractor = RegionExtractor(extractor_config)
    return extractor.extract(binary_mask, change_score)