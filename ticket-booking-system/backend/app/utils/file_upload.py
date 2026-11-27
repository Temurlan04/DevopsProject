from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile

from app.core.config import settings
from app.core.exceptions import BadRequestError

ALLOWED_IMAGE_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}
MAX_IMAGE_SIZE = 5 * 1024 * 1024  # 5MB


async def save_uploaded_image(file: UploadFile, subfolder: str = "events") -> str:
    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise BadRequestError("Only JPEG, PNG, and WEBP images are allowed.")

    content = await file.read()
    if len(content) > MAX_IMAGE_SIZE:
        raise BadRequestError("Image size must not exceed 5 MB.")

    ext = ALLOWED_IMAGE_TYPES[file.content_type]
    filename = f"{uuid4().hex}{ext}"
    target_dir = Path(settings.UPLOAD_DIR) / subfolder
    target_dir.mkdir(parents=True, exist_ok=True)
    target_path = target_dir / filename
    target_path.write_bytes(content)
    return f"/uploads/{subfolder}/{filename}"
