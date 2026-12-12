"""Application configuration via pydantic-settings."""

from __future__ import annotations

from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    host: str = "127.0.0.1"
    port: int = 8000
    cors_origins: List[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    data_dir: Path = Path("data")
    max_upload_mb: int = 500
    ephemeral_ttl_hours: int = 24
    proxy_max_edge: int = 1280

    replicate_api_token: str = ""
    fal_key: str = ""

    @property
    def base_data_dir(self) -> Path:
        if self.data_dir.is_absolute():
            return self.data_dir
        return Path(__file__).resolve().parent.parent / self.data_dir

    @property
    def uploads_dir(self) -> Path:
        return self.base_data_dir / "uploads"

    @property
    def proxies_dir(self) -> Path:
        return self.base_data_dir / "proxies"

    @property
    def outputs_dir(self) -> Path:
        return self.base_data_dir / "outputs"

    @property
    def models_dir(self) -> Path:
        return self.base_data_dir / "models"

    @property
    def db_path(self) -> Path:
        return self.base_data_dir / "media_enhancer.db"

    def ensure_dirs(self) -> None:
        for d in (
            self.base_data_dir,
            self.uploads_dir,
            self.proxies_dir,
            self.outputs_dir,
            self.models_dir,
        ):
            d.mkdir(parents=True, exist_ok=True)


settings = Settings()
