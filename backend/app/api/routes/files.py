from fastapi import APIRouter, Depends
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.exceptions import ResourceNotFoundError
from app.models.generated_file import GeneratedFile
from app.models.user import User
from app.models.video import Video
from app.services.storage.backend import get_storage_backend

router = APIRouter(prefix="/files", tags=["Generated Files"])


@router.get("/{file_id}/download")
def download_generated_file(
    file_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    file_record = db.get(GeneratedFile, file_id)
    if not file_record:
        raise ResourceNotFoundError("Generated file not found.", code="FILE_NOT_FOUND")
    video = db.query(Video).filter(Video.id == file_record.video_id, Video.owner_id == current_user.id).first()
    if not video:
        raise ResourceNotFoundError("Generated file not found.", code="FILE_NOT_FOUND")

    storage = get_storage_backend()
    content = storage.read_bytes(file_record.storage_key)
    return Response(
        content=content,
        media_type=file_record.mime_type,
        headers={
            "Content-Disposition": f'attachment; filename="{file_record.file_name}"',
        },
    )
