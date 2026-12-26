import io
import re
import uuid
from pathlib import Path
from typing import Tuple
from fastapi import HTTPException, UploadFile, status
from PIL import Image, ImageOps
from app.config import settings

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}


def sanitize_filename(filename: str) -> str:
    base = Path(filename or "upload.png").name
    cleaned = re.sub(r"[^a-zA-Z0-9._-]", "_", base)
    return cleaned[:100] or "upload.png"


def resolve_storage_path(url_or_path: str) -> Path:
    """Safely resolve a /storage/... URL or relative storage path inside settings.storage_path."""
    cleaned = url_or_path.lstrip("/")
    if cleaned.startswith("storage/"):
        cleaned = cleaned[len("storage/"):]
    candidate = (settings.storage_path / cleaned).resolve()
    storage_root = settings.storage_path.resolve()
    if storage_root not in candidate.parents and candidate != storage_root:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid storage path reference.",
        )
    return candidate


async def validate_and_save_upload(file: UploadFile, subdir: str = "") -> Tuple[Path, dict]:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename.")

    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format '{ext}'. Allowed formats: JPG, JPEG, PNG, WEBP.",
        )

    raw_bytes = await file.read()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(raw_bytes) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds {settings.MAX_UPLOAD_SIZE_MB} MB upload limit.",
        )

    try:
        img = Image.open(io.BytesIO(raw_bytes))
        img.verify()
        img = Image.open(io.BytesIO(raw_bytes))
        img = ImageOps.exif_transpose(img)
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail="Uploaded file is corrupted or not a valid image.",
        ) from exc

    if (img.format or "").upper() not in ALLOWED_FORMATS and ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Image signature does not match JPG, PNG, or WEBP.",
        )

    width, height = img.size
    if width < settings.MIN_IMAGE_DIM or height < settings.MIN_IMAGE_DIM:
        raise HTTPException(
            status_code=400,
            detail=f"Image resolution ({width}x{height}) is too small. Minimum required is {settings.MIN_IMAGE_DIM}x{settings.MIN_IMAGE_DIM} px.",
        )
    if width > settings.MAX_IMAGE_DIM or height > settings.MAX_IMAGE_DIM:
        raise HTTPException(
            status_code=400,
            detail=f"Image resolution ({width}x{height}) exceeds maximum {settings.MAX_IMAGE_DIM}x{settings.MAX_IMAGE_DIM} px.",
        )

    target_dir = settings.uploads_dir / subdir if subdir else settings.uploads_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    unique_name = f"{uuid.uuid4().hex}_{sanitize_filename(file.filename)}"
    if Path(unique_name).suffix.lower() not in ALLOWED_EXTENSIONS:
        unique_name += ".png"
    save_path = target_dir / unique_name

    # Re-encode clean image to strip unsafe metadata/EXIF payloads
    save_format = "PNG" if ext == ".png" else ("WEBP" if ext == ".webp" else "JPEG")
    if save_format == "JPEG" and img.mode in ("RGBA", "P", "LA"):
        img = img.convert("RGB")
    elif save_format in ("PNG", "WEBP") and img.mode == "P":
        img = img.convert("RGBA")

    img.save(save_path, format=save_format, quality=95 if save_format != "PNG" else None)

    rel = save_path.relative_to(settings.storage_path).as_posix()
    meta = {
        "filename": sanitize_filename(file.filename),
        "storage_url": f"/storage/{rel}",
        "width": width,
        "height": height,
        "size_bytes": len(raw_bytes),
        "format": save_format,
    }
    return save_path, meta
