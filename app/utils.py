from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path
from typing import BinaryIO
from uuid import uuid4

from fastapi import HTTPException, UploadFile, status


def build_storage_path(root: Path, original_filename: str, now: datetime | None = None) -> Path:
    now = now or datetime.now(timezone.utc)
    date_segment = now.astimezone().strftime("%Y%m%d")
    suffix = Path(original_filename).suffix
    unique_name = f"{uuid4().hex}{suffix}"
    return root / date_segment / unique_name


def ensure_parent_dir(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def save_upload_file(upload: UploadFile, destination: Path, max_size: int) -> int:
    ensure_parent_dir(destination)
    size = 0
    chunk_size = 1024 * 1024

    with destination.open("wb") as buffer:
        while True:
            chunk = upload.file.read(chunk_size)
            if not chunk:
                break
            size += len(chunk)
            if size > max_size:
                buffer.close()
                destination.unlink(missing_ok=True)
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail="Uploaded file exceeds configured max size.",
                )
            buffer.write(chunk)

    # Reset file pointer for potential reuse
    upload.file.seek(0)
    return size


def build_file_url(base_url: str, file_path: Path, root: Path, mount_path: str = "files") -> str:
    relative_path = file_path.relative_to(root)
    mount_path = mount_path.strip("/")
    return f"{base_url}/{mount_path}/{relative_path.as_posix()}"


def remove_file(path: Path) -> None:
    try:
        path.unlink()
    except FileNotFoundError:
        return
    except OSError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to remove file: {exc}",
        ) from exc
