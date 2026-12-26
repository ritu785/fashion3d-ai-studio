import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, DateTime, ForeignKey, Text, Integer, Boolean, JSON
from sqlalchemy.orm import relationship
from app.database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=_uuid)
    name = Column(String(120), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    projects = relationship("Project", back_populates="user", cascade="all, delete-orphan")


class Project(Base):
    __tablename__ = "projects"

    id = Column(String(36), primary_key=True, default=_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    project_name = Column(String(200), nullable=False)
    original_image_url = Column(String(512), nullable=True)
    reference_image_urls = Column(JSON, default=list)
    status = Column(String(50), default="created", nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    user = relationship("User", back_populates="projects")
    analyses = relationship("ImageAnalysis", back_populates="project", cascade="all, delete-orphan")
    models = relationship("GeneratedModel", back_populates="project", cascade="all, delete-orphan")


class ImageAnalysis(Base):
    __tablename__ = "image_analysis"

    id = Column(String(36), primary_key=True, default=_uuid)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    garment_category = Column(String(120), nullable=False)
    garment_name = Column(String(200), nullable=True)
    fashion_style = Column(String(120), nullable=True)
    design_description = Column(Text, nullable=True)
    attributes = Column(JSON, default=dict)
    color_palette = Column(JSON, default=list)
    fabric_estimates = Column(JSON, default=dict)
    confidence_scores = Column(JSON, default=dict)
    observed_details = Column(JSON, default=list)
    estimated_details = Column(JSON, default=list)
    limitations = Column(JSON, default=list)
    pose_data = Column(JSON, default=dict)
    segmentation_url = Column(String(512), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    project = relationship("Project", back_populates="analyses")


class GeneratedModel(Base):
    __tablename__ = "generated_models"

    id = Column(String(36), primary_key=True, default=_uuid)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    avatar_asset = Column(String(512), nullable=True)
    garment_asset = Column(String(512), nullable=True)
    glb_url = Column(String(512), nullable=True)
    gltf_url = Column(String(512), nullable=True)
    obj_url = Column(String(512), nullable=True)
    mtl_url = Column(String(512), nullable=True)
    preview_url = Column(String(512), nullable=True)
    render_urls = Column(JSON, default=dict)
    texture_urls = Column(JSON, default=dict)
    avatar_config = Column(JSON, default=dict)
    garment_metadata = Column(JSON, default=dict)
    mesh_stats = Column(JSON, default=dict)
    generation_status = Column(String(50), default="pending", nullable=False)
    version = Column(Integer, default=1, nullable=False)
    is_original = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    project = relationship("Project", back_populates="models")
    customizations = relationship("Customization", back_populates="model", cascade="all, delete-orphan")


class Customization(Base):
    __tablename__ = "customizations"

    id = Column(String(36), primary_key=True, default=_uuid)
    model_id = Column(String(36), ForeignKey("generated_models.id", ondelete="CASCADE"), nullable=False, index=True)
    modification_data = Column(JSON, default=dict)
    resulting_glb_url = Column(String(512), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    model = relationship("GeneratedModel", back_populates="customizations")


class BackgroundJob(Base):
    __tablename__ = "background_jobs"

    id = Column(String(36), primary_key=True, default=_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=True, index=True)
    job_type = Column(String(50), nullable=False)  # analysis | generation | export | customization
    status = Column(String(32), default="queued", nullable=False)  # queued | processing | completed | failed | cancelled
    current_stage = Column(String(120), default="Queued", nullable=False)
    stage_index = Column(Integer, default=0, nullable=False)
    total_stages = Column(Integer, default=12, nullable=False)
    progress_percent = Column(Integer, default=0, nullable=False)
    stage_logs = Column(JSON, default=list)
    result_data = Column(JSON, default=dict)
    error_message = Column(Text, nullable=True)
    cancel_requested = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)
