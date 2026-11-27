from fastapi import APIRouter, Depends, File, Query, UploadFile

from app.api.deps import require_roles
from app.models.user import User, UserRole
from app.schemas.common import ok
from app.utils.file_upload import save_uploaded_image

router = APIRouter(prefix="/uploads", tags=["Uploads"])


@router.post("/image")
async def upload_image(
    file: UploadFile = File(...),
    folder: str = Query("events", pattern="^(events|venues)$"),
    _: User = Depends(require_roles(UserRole.ORGANIZER, UserRole.ADMIN)),
):
    url = await save_uploaded_image(file, subfolder=folder)
    return ok({"url": url}, "Image uploaded successfully")
