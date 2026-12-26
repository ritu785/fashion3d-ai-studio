from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    APP_NAME: str = "Fashion3D AI Studio"
    APP_ENV: str = "development"
    DEBUG: bool = True
    SECRET_KEY: str = "fashion3d-dev-secret-change-in-production-9f8e7d6c5b4a"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    DATABASE_URL: str = f"sqlite:///{(PROJECT_ROOT / 'storage' / 'fashion3d.db').as_posix()}"
    REDIS_URL: str = ""

    STORAGE_DIR: str = str(PROJECT_ROOT / "storage")
    MAX_UPLOAD_SIZE_MB: int = 25
    MIN_IMAGE_DIM: int = 128
    MAX_IMAGE_DIM: int = 8192

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    # Modular AI backend selectors
    SEGMENTATION_BACKEND: str = "rembg_grabcut"
    POSE_BACKEND: str = "cv_landmark"
    RECONSTRUCTION_BACKEND: str = "silhouette_drape_3d"

    # Optional external API keys / GPU checkpoints (never exposed to frontend)
    OPENAI_API_KEY: str = ""
    GEMINI_API_KEY: str = ""
    REPLICATE_API_TOKEN: str = ""
    HUGGINGFACE_TOKEN: str = ""
    BLENDER_EXECUTABLE: str = ""
    SMPL_MODEL_DIR: str = ""
    SAM2_CHECKPOINT_PATH: str = ""
    TRELLIS_MODEL_ID: str = "microsoft/TRELLIS-image-large"
    HUNYUAN3D_MODEL_ID: str = "tencent/Hunyuan3D-2"

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def storage_path(self) -> Path:
        p = Path(self.STORAGE_DIR)
        if not p.is_absolute():
            p = (PROJECT_ROOT / "backend" / p).resolve()
        return p

    @property
    def uploads_dir(self) -> Path:
        return self.storage_path / "uploads"

    @property
    def models_dir(self) -> Path:
        return self.storage_path / "generated_models"

    @property
    def textures_dir(self) -> Path:
        return self.storage_path / "textures"

    @property
    def previews_dir(self) -> Path:
        return self.storage_path / "previews"

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    def ensure_storage_dirs(self) -> None:
        for d in (
            self.storage_path,
            self.uploads_dir,
            self.models_dir,
            self.textures_dir,
            self.previews_dir,
        ):
            d.mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_storage_dirs()
