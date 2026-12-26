from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field


# --- Auth ---
class UserRegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=128)


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    email: str
    created_at: datetime


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# --- Projects ---
class ProjectCreateRequest(BaseModel):
    project_name: str = Field(..., min_length=1, max_length=200)
    original_image_url: Optional[str] = None
    reference_image_urls: List[str] = Field(default_factory=list)


class ProjectUpdateRequest(BaseModel):
    project_name: str = Field(..., min_length=1, max_length=200)


class ProjectSummaryResponse(BaseModel):
    id: str
    project_name: str
    original_image_url: Optional[str]
    reference_image_urls: List[str] = Field(default_factory=list)
    status: str
    created_at: datetime
    updated_at: datetime
    latest_analysis: Optional[Dict[str, Any]] = None
    latest_model: Optional[Dict[str, Any]] = None


# --- Analysis ---
class AnalyzeImageRequest(BaseModel):
    project_id: Optional[str] = None
    image_url: str
    reference_image_urls: List[str] = Field(default_factory=list)
    project_name: Optional[str] = None
    run_async: bool = False


class AnalysisUpdateRequest(BaseModel):
    garment_category: Optional[str] = None
    garment_name: Optional[str] = None
    fashion_style: Optional[str] = None
    design_description: Optional[str] = None
    attributes: Optional[Dict[str, Any]] = None
    fabric_estimates: Optional[Dict[str, Any]] = None
    color_palette: Optional[List[Dict[str, Any]]] = None


# --- Avatar & Garment Reconstruction ---
class AvatarConfig(BaseModel):
    avatar_type: str = Field(default="feminine", pattern="^(feminine|masculine|child|mannequin)$")
    body_proportions: str = Field(default="average", pattern="^(slim|average|athletic|curvy|plus_size)$")
    pose: str = Field(
        default="standing",
        pattern="^(standing|runway|walking|side|three_quarter|editorial|neutral|image_matched)$",
    )
    hairstyle: str = Field(default="sleek_bun")
    skin_tone: str = Field(default="#D8A98A")


class GenerateAvatarRequest(BaseModel):
    project_id: Optional[str] = None
    avatar_config: AvatarConfig = Field(default_factory=AvatarConfig)
    pose_data: Optional[Dict[str, Any]] = None


class ReconstructGarmentRequest(BaseModel):
    project_id: str
    image_url: str
    analysis_overrides: Optional[Dict[str, Any]] = None


class GenerateFashionModelRequest(BaseModel):
    project_id: str
    image_url: Optional[str] = None
    analysis_id: Optional[str] = None
    avatar_config: AvatarConfig = Field(default_factory=AvatarConfig)
    analysis_overrides: Optional[Dict[str, Any]] = None


# --- Customization & Export ---
class CustomizeModelRequest(BaseModel):
    model_id: str
    modifications: Dict[str, Any] = Field(default_factory=dict)
    save_as_new_version: bool = True


class ExportModelRequest(BaseModel):
    model_id: str
    formats: List[str] = Field(default_factory=lambda: ["glb", "gltf", "obj", "png"])
    png_views: List[str] = Field(
        default_factory=lambda: ["front", "back", "side", "three_quarter", "white_studio", "transparent"]
    )
