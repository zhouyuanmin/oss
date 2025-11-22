from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from .config import Settings


logger = logging.getLogger(__name__)


def cleanup_directory(root: Path, retention_days: int) -> dict[str, int]:
    summary = {"files_deleted": 0, "bytes_reclaimed": 0, "dirs_deleted": 0}

    if retention_days < 0 or not root.exists():
        return summary

    cutoff = datetime.now(timezone.utc) - timedelta(days=retention_days)

    for dirpath, _, filenames in os.walk(root, topdown=False):
        current_dir = Path(dirpath)

        for filename in filenames:
            file_path = current_dir / filename
            try:
                stat = file_path.stat()
            except FileNotFoundError:
                continue

            file_mtime = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc)
            if file_mtime <= cutoff:
                try:
                    file_path.unlink()
                    summary["files_deleted"] += 1
                    summary["bytes_reclaimed"] += stat.st_size
                except OSError as exc:
                    logger.warning("Failed to delete file %s: %s", file_path, exc)

        # Remove empty directories
        if current_dir != root:
            try:
                current_dir.rmdir()
                summary["dirs_deleted"] += 1
            except OSError:
                # Directory not empty or removal failed; ignore.
                continue

    return summary


def run_storage_cleanup(settings: Settings) -> None:
    summary = cleanup_directory(settings.storage_root, settings.retention_days)
    logger.info("Storage cleanup summary: %s", summary)


def run_tmp_cleanup(settings: Settings) -> None:
    summary = cleanup_directory(settings.tmp_root, settings.tmp_retention_days)
    logger.info("Tmp cleanup summary: %s", summary)


def setup_scheduler(settings: Settings) -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler(timezone=timezone.utc)

    scheduler.add_job(
        run_storage_cleanup,
        trigger=IntervalTrigger(hours=24),
        args=[settings],
        id="cleanup-storage",
        replace_existing=True,
    )

    scheduler.add_job(
        run_tmp_cleanup,
        trigger=IntervalTrigger(hours=1),
        args=[settings],
        id="cleanup-tmp",
        replace_existing=True,
    )

    return scheduler
