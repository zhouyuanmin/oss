from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile, status
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .cleanup import run_storage_cleanup, run_tmp_cleanup, setup_scheduler
from .config import Settings, get_settings
from .utils import build_file_url, build_storage_path, save_upload_file


logger = logging.getLogger(__name__)


def get_app_settings() -> Settings:
    return get_settings()


settings = get_app_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    scheduler = setup_scheduler(settings)
    scheduler.start()
    logger.info("Cleanup scheduler started.")

    try:
        await asyncio.to_thread(run_storage_cleanup, settings)
        await asyncio.to_thread(run_tmp_cleanup, settings)
        yield
    finally:
        scheduler.shutdown(wait=False)
        logger.info("Cleanup scheduler stopped.")


app = FastAPI(title="FastAPI File Service", lifespan=lifespan)

app.mount("/files", StaticFiles(directory=settings.storage_root, check_dir=True), name="files")
app.mount("/tmp", StaticFiles(directory=settings.tmp_root, check_dir=True), name="tmp")


@app.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_file(
    file: UploadFile = File(...),
    filename: str = Form(...),
    path: str = Form("files"),
    settings: Settings = Depends(get_app_settings),
):
    if not filename:
        filename = file.filename or "uploaded_file"

    normalized_path = (path or "files").strip().lower()

    if normalized_path in {"", "files", "storage", "default"}:
        target_root = settings.storage_root
        mount_path = "files"
    elif normalized_path == "tmp":
        target_root = settings.tmp_root
        mount_path = "tmp"
    else:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported path value.")

    now = datetime.now(timezone.utc)
    destination = build_storage_path(target_root, filename, now=now)

    try:
        size = await asyncio.to_thread(save_upload_file, file, destination, settings.upload_max_size)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Failed to persist uploaded file: %s", exc)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to store file.") from exc

    file_url = build_file_url(settings.normalized_base_url, destination, target_root, mount_path=mount_path)

    return JSONResponse(
        status_code=status.HTTP_201_CREATED,
        content={
            "url": file_url,
            "size": size,
            "path": f"{mount_path}/{destination.relative_to(target_root).as_posix()}",
        },
    )


@app.get("/healthz")
async def healthcheck():
    return {"status": "ok"}
