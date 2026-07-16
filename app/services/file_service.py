"""File service — handles validated file uploads for task attachments."""
import uuid
from pathlib import Path

import aiofiles
from fastapi import UploadFile

from app.core.config import settings
from app.core.exceptions import BadRequestException

ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".doc", ".docx", ".txt", ".csv", ".xlsx"}


class FileService:
    def __init__(self, upload_dir: str = settings.UPLOAD_DIR):
        self.upload_dir = Path(upload_dir)
        self.upload_dir.mkdir(parents=True, exist_ok=True)

    def _validate(self, file: UploadFile) -> str:
        suffix = Path(file.filename or "").suffix.lower()
        if suffix not in ALLOWED_EXTENSIONS:
            raise BadRequestException(
                f"Unsupported file type '{suffix}'. Allowed types: {', '.join(sorted(ALLOWED_EXTENSIONS))}"
            )
        return suffix

    async def save_task_attachment(self, task_id: uuid.UUID, file: UploadFile) -> str:
        suffix = self._validate(file)
        max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024

        destination = self.upload_dir / f"task_{task_id}_{uuid.uuid4().hex}{suffix}"
        size = 0
        async with aiofiles.open(destination, "wb") as out_file:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > max_bytes:
                    await out_file.close()
                    destination.unlink(missing_ok=True)
                    raise BadRequestException(
                        f"File exceeds the maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB}MB"
                    )
                await out_file.write(chunk)

        return str(destination)
