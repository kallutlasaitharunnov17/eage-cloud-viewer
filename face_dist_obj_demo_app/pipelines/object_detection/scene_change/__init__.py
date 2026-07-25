from .alignment import align_images, ImageAlignment, ORBHomographyAlignment, ECCAlignment, AlignmentFactory
from .change_detector import detect_changes, ChangeDetector, SSIMChangeDetector, AbsoluteDifferenceDetector, HybridChangeDetector, ChangeDetectorFactory
from .region_extractor import extract_regions, RegionExtractor, ChangedRegion
from .decision_engine import analyze_scene_changes, DecisionEngine, DetectionResult, DetectionStatus, SeverityLevel
from .visualization import visualize_scene_change, SceneChangeVisualizer, draw_detections
from .config import config, SceneChangeConfig

# Main API functions (imported directly from module to avoid circular import)
from .main import run_scene_change_detection, detect_scene_changes

__all__ = [
    'align_images',
    'ImageAlignment',
    'ORBHomographyAlignment', 
    'ECCAlignment',
    'AlignmentFactory',
    'detect_changes',
    'ChangeDetector',
    'SSIMChangeDetector',
    'AbsoluteDifferenceDetector',
    'HybridChangeDetector',
    'ChangeDetectorFactory',
    'extract_regions',
    'RegionExtractor',
    'ChangedRegion',
    'analyze_scene_changes',
    'DecisionEngine',
    'DetectionResult',
    'DetectionStatus',
    'SeverityLevel',
    'visualize_scene_change',
    'SceneChangeVisualizer',
    'draw_detections',
    'config',
    'SceneChangeConfig',
    'run_scene_change_detection',
    'detect_scene_changes'
]

__version__ = "1.0.0"