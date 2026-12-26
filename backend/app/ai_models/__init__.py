from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, Optional
import numpy as np


class BaseSegmentationAdapter(ABC):
    name: str = "base"

    @abstractmethod
    def segment(self, image_rgb: np.ndarray) -> Dict[str, Any]:
        """Return foreground mask, garment region mask, confidence, and engine metadata."""


class BasePoseAdapter(ABC):
    name: str = "base"

    @abstractmethod
    def estimate_pose(self, image_rgb: np.ndarray, foreground_mask: np.ndarray) -> Dict[str, Any]:
        """Return human detection count, landmarks, orientation, visible/occluded regions."""


class BaseBodyAdapter(ABC):
    name: str = "base"

    @abstractmethod
    def build_body(self, avatar_config: Dict[str, Any], pose_data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Return 3D body mesh parts, joint frame coordinates, and metadata."""


class BaseGarmentReconstructionAdapter(ABC):
    name: str = "base"

    @abstractmethod
    def reconstruct(
        self,
        image_rgb: np.ndarray,
        garment_mask: np.ndarray,
        analysis: Dict[str, Any],
        body_info: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Return reconstructed 3D garment sub-meshes and UV coordinates."""
