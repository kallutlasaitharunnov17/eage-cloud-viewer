from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
import numpy as np
import cv2
from ...object_detection import run_object_detection
from .config import config


class DetectionStatus(Enum):
    NO_SCENE_CHANGE = "No Scene Change"
    NEW_OBJECT_DETECTED = "New Object Detected"
    UNKNOWN_STRUCTURE = "Unknown Structure"


class SeverityLevel(Enum):
    NONE = "None"
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"
    CRITICAL = "Critical"


@dataclass
class DetectionResult:
    status: DetectionStatus
    severity: SeverityLevel
    object_class: Optional[str] = None
    confidence: Optional[float] = None
    bbox: Optional[Tuple[int, int, int, int]] = None
    region: Optional[Dict[str, Any]] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        result = {
            'status': self.status.value,
            'severity': self.severity.value
        }
        if self.object_class:
            result['object_class'] = self.object_class
        if self.confidence is not None:
            result['confidence'] = self.confidence
        if self.bbox:
            result['bbox'] = self.bbox
        if self.region:
            result['region'] = self.region
        if self.metadata:
            result['metadata'] = self.metadata
        return result


class DecisionEngine:
    def __init__(self, engine_config: Optional[Dict[str, Any]] = None):
        self.cfg = engine_config or config.get_section('decision_engine')
        self.yolo_confidence_threshold = self.cfg.get('yolo_confidence_threshold', 0.3)
        self.enable_unknown_structure = self.cfg.get('enable_unknown_structure', True)
        self.unknown_structure_threshold = self.cfg.get('unknown_structure_threshold', 0.05)
        self.unknown_severity = self.cfg.get('unknown_severity', 'High')
        self.known_object_severity_map = self.cfg.get('known_object_severity', {
            'person': 'High',
            'vehicle': 'Medium',
            'truck': 'High',
            'car': 'Medium',
            'motorcycle': 'Low',
            'bicycle': 'Low',
            'bus': 'High',
            'train': 'High',
            'boat': 'Medium',
            'backpack': 'Low',
            'handbag': 'Low',
            'suitcase': 'Low',
            'tent': 'Medium',
            'barrier': 'Medium'
        })

    def analyze(self, regions: List[Dict[str, Any]], 
                reference_image: np.ndarray,
                current_image: np.ndarray) -> List[DetectionResult]:
        results = []

        if not regions:
            results.append(DetectionResult(
                status=DetectionStatus.NO_SCENE_CHANGE,
                severity=SeverityLevel.NONE
            ))
            return results

        for region in regions:
            result = self._analyze_region(region, reference_image, current_image)
            results.append(result)

        return results

    def _analyze_region(self, region: Dict[str, Any], 
                        reference_image: np.ndarray,
                        current_image: np.ndarray) -> DetectionResult:
        x1, y1, x2, y2 = region['bbox']
        
        roi_current = current_image[y1:y2, x1:x2]
        roi_ref = reference_image[y1:y2, x1:x2]

        if roi_current.size == 0 or roi_ref.size == 0:
            return self._create_unknown_structure(region)

        roi_current_rgb = cv2.cvtColor(roi_current, cv2.COLOR_BGR2RGB) if len(roi_current.shape) == 3 else roi_current

        try:
            _, detections = run_object_detection(roi_current_rgb)
        except Exception:
            detections = []

        if detections:
            best_detection = max(detections, key=lambda d: d.get('conf', 0))
            conf = best_detection.get('conf', 0)
            
            if conf >= self.yolo_confidence_threshold:
                obj_class = best_detection.get('class', 'Unknown')
                severity_str = self.known_object_severity_map.get(obj_class.lower(), 'Medium')
                severity = self._parse_severity(severity_str)
                
                return DetectionResult(
                    status=DetectionStatus.NEW_OBJECT_DETECTED,
                    severity=severity,
                    object_class=obj_class,
                    confidence=conf,
                    bbox=region['bbox'],
                    region=region,
                    metadata={'detection_method': 'YOLO', 'all_detections': detections}
                )

        if self.enable_unknown_structure:
            region_area = region.get('area', 0)
            image_area = current_image.shape[0] * current_image.shape[1]
            relative_area = region_area / image_area if image_area > 0 else 0
            
            if relative_area >= self.unknown_structure_threshold:
                return self._create_unknown_structure(region, relative_area)

        return DetectionResult(
            status=DetectionStatus.NO_SCENE_CHANGE,
            severity=SeverityLevel.NONE,
            region=region,
            metadata={'reason': 'Below unknown structure threshold'}
        )

    def _create_unknown_structure(self, region: Dict[str, Any], relative_area: float) -> DetectionResult:
        severity_str = self.unknown_severity
        severity = self._parse_severity(severity_str)
        
        if relative_area > 0.1:
            severity = SeverityLevel.CRITICAL
        elif relative_area > 0.05:
            severity = SeverityLevel.HIGH
        elif relative_area > 0.02:
            severity = SeverityLevel.MEDIUM

        return DetectionResult(
            status=DetectionStatus.UNKNOWN_STRUCTURE,
            severity=severity,
            bbox=region['bbox'],
            region=region,
            metadata={
                'detection_method': 'Scene Difference',
                'relative_area': relative_area,
                'reason': 'Changed region detected but YOLO could not classify'
            }
        )

    def _parse_severity(self, severity_str: str) -> SeverityLevel:
        severity_map = {
            'none': SeverityLevel.NONE,
            'low': SeverityLevel.LOW,
            'medium': SeverityLevel.MEDIUM,
            'high': SeverityLevel.HIGH,
            'critical': SeverityLevel.CRITICAL
        }
        return severity_map.get(severity_str.lower(), SeverityLevel.MEDIUM)

    def generate_summary(self, results: List[DetectionResult], 
                         reference_time: str = "08:00",
                         current_time: str = "16:00") -> Dict[str, Any]:
        new_objects = [r for r in results if r.status == DetectionStatus.NEW_OBJECT_DETECTED]
        unknown_structures = [r for r in results if r.status == DetectionStatus.UNKNOWN_STRUCTURE]
        no_changes = [r for r in results if r.status == DetectionStatus.NO_SCENE_CHANGE]

        total_changes = len(new_objects) + len(unknown_structures)
        
        if total_changes == 0:
            overall_status = "No Scene Change"
        elif unknown_structures:
            overall_status = "Potential Intrusion"
        else:
            overall_status = "New Objects Detected"

        max_severity = SeverityLevel.NONE
        for r in results:
            if r.severity.value == 'Critical':
                max_severity = SeverityLevel.CRITICAL
            elif r.severity.value == 'High' and max_severity != SeverityLevel.CRITICAL:
                max_severity = SeverityLevel.HIGH
            elif r.severity.value == 'Medium' and max_severity not in [SeverityLevel.CRITICAL, SeverityLevel.HIGH]:
                max_severity = SeverityLevel.MEDIUM
            elif r.severity.value == 'Low' and max_severity == SeverityLevel.NONE:
                max_severity = SeverityLevel.LOW

        return {
            'reference_time': reference_time,
            'current_time': current_time,
            'detected_changes': [r.to_dict() for r in results if r.status != DetectionStatus.NO_SCENE_CHANGE],
            'total_changes': total_changes,
            'new_objects_count': len(new_objects),
            'unknown_structures_count': len(unknown_structures),
            'overall_status': overall_status,
            'max_severity': max_severity.value
        }


def analyze_scene_changes(regions: List[Dict[str, Any]], 
                          reference_image: np.ndarray,
                          current_image: np.ndarray,
                          engine_config: Optional[Dict[str, Any]] = None) -> Tuple[List[DetectionResult], Dict[str, Any]]:
    engine = DecisionEngine(engine_config)
    results = engine.analyze(regions, reference_image, current_image)
    summary = engine.generate_summary(results)
    return results, summary