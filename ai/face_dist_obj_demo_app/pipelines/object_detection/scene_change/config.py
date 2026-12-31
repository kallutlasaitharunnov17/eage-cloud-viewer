import json
import os
from typing import Dict, Any, Optional


class SceneChangeConfig:
    _instance: Optional['SceneChangeConfig'] = None
    _config: Dict[str, Any] = {}

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if not self._config:
            self.load_config()

    def load_config(self, config_path: Optional[str] = None):
        if config_path is None:
            base_dir = os.path.dirname(os.path.abspath(__file__))
            
            local_config = os.path.join(base_dir, 'config.json')
            external_config = os.path.join(base_dir, '..', '..', 'config', 'scene_change_config.json')
            
            if os.path.exists(local_config):
                config_path = local_config
            else:
                config_path = os.path.normpath(external_config)

        config_path = os.path.normpath(config_path)

        if os.path.exists(config_path):
            with open(config_path, 'r', encoding='utf-8') as f:
                raw = json.load(f)
                self._config = raw.get('scene_change', raw)
        else:
            self._config = self._default_config()
            if os.path.dirname(config_path):
                os.makedirs(os.path.dirname(config_path), exist_ok=True)
            try:
                self.save_config(config_path)
            except OSError:
                pass

    def _default_config(self) -> Dict[str, Any]:
        return {
            "alignment": {
                "enabled": True,
                "method": "orb_homography",
                "orb_features": 5000,
                "orb_scale_factor": 1.2,
                "orb_n_levels": 8,
                "orb_edge_threshold": 31,
                "orb_first_level": 0,
                "orb_wta_k": 2,
                "orb_score_type": 0,
                "orb_patch_size": 31,
                "orb_fast_threshold": 20,
                "ecc_warp_mode": "MOTION_HOMOGRAPHY",
                "ecc_iterations": 50,
                "ecc_eps": 1e-6
            },
            "change_detection": {
                "method": "ssim",
                "ssim_threshold": 0.85,
                "diff_threshold": 30,
                "gaussian_blur_ksize": 3
            },
            "noise_filtering": {
                "morph_kernel_size": 5,
                "morph_iterations": 2,
                "min_change_area": 500,
                "max_change_area": 500000,
                "shadow_threshold": 40,
                "lighting_compensation": True
            },
            "region_extraction": {
                "min_area": 500,
                "max_area": 500000,
                "padding": 20,
                "merge_overlapping": True,
                "merge_iou_threshold": 0.3
            },
            "object_detection": {
                "confidence_threshold": 0.35,
                "iou_threshold": 0.45,
                "run_on_full_image": False
            },
            "decision_engine": {
                "yolo_confidence_threshold": 0.35,
                "enable_unknown_structure": True,
                "unknown_structure_severity": "Possible Intrusion"
            },
            "visualization": {
                "save_change_mask": True,
                "save_annotated": True,
                "save_reference": True,
                "save_current": True,
                "output_dir": "results/scene_change",
                "known_object_color": [0, 255, 0],
                "unknown_structure_color": [0, 0, 255],
                "change_region_color": [255, 255, 0],
                "line_thickness": 2,
                "font_scale": 0.6,
                "font_thickness": 2
            },
            "reporting": {
                "reference_time": "08:00",
                "current_time": "16:00",
                "save_report": True
            }
        }

    def save_config(self, config_path: Optional[str] = None):
        if config_path is None:
            base_dir = os.path.dirname(os.path.abspath(__file__))
            config_path = os.path.join(base_dir, '..', '..', 'config', 'scene_change_config.json')
        config_path = os.path.normpath(config_path)
        if os.path.dirname(config_path):
            os.makedirs(os.path.dirname(config_path), exist_ok=True)
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump({'scene_change': self._config}, f, indent=2)

    def get_section(self, section: str) -> Dict[str, Any]:
        return self._config.get(section, {})

    def get(self, key: str, default: Any = None) -> Any:
        keys = key.split('.')
        value = self._config
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
            else:
                return default
            if value is None:
                return default
        return value

    def set(self, key: str, value: Any):
        keys = key.split('.')
        config = self._config
        for k in keys[:-1]:
            config = config.setdefault(k, {})
        config[keys[-1]] = value


config = SceneChangeConfig()