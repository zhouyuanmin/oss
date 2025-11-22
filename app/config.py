from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel, Field, HttpUrl, field_validator


load_dotenv()


class Settings(BaseModel):
    storage_root: Path = Field(...)
    tmp_root: Path = Field(...)
    base_url: HttpUrl = Field(...)
    retention_days: int = Field(30, ge=-1)
    tmp_retention_days: int = Field(7, ge=0)
    upload_max_size: int = Field(50 * 1024 * 1024, ge=1)

    @field_validator("storage_root", "tmp_root", mode="before")
    @classmethod
    def convert_to_path(cls, value: str | Path) -> Path:
        if isinstance(value, Path):
            return value
        if not value:
            raise ValueError("Path cannot be empty.")
        return Path(value).expanduser().resolve()

    def ensure_directories(self) -> None:
        self.storage_root.mkdir(parents=True, exist_ok=True)
        self.tmp_root.mkdir(parents=True, exist_ok=True)

    @property
    def normalized_base_url(self) -> str:
        return str(self.base_url).rstrip("/")


def _load_settings_from_env() -> dict[str, str]:
    env = os.environ
    required_keys = ["STORAGE_ROOT", "TMP_ROOT", "BASE_URL"]
    missing = [key for key in required_keys if not env.get(key)]
    if missing:
        joined = ", ".join(missing)
        raise ValueError(f"Missing required environment variables: {joined}")

    return {
        "storage_root": env["STORAGE_ROOT"],
        "tmp_root": env["TMP_ROOT"],
        "base_url": env["BASE_URL"],
        "retention_days": env.get("RETENTION_DAYS", "30"),
        "tmp_retention_days": env.get("TMP_RETENTION_DAYS", "7"),
        "upload_max_size": env.get("UPLOAD_MAX_SIZE", str(50 * 1024 * 1024)),
    }


@lru_cache
def get_settings() -> Settings:
    data = _load_settings_from_env()
    settings = Settings(**data)
    settings.ensure_directories()
    return settings
