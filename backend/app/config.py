"""Environment-driven configuration. No secrets are hardcoded; see .env.example."""
from __future__ import annotations

import secrets
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "HormonIQ"
    # SQLite by default for local development; use postgresql+psycopg://... in production.
    database_url: str = f"sqlite:///{BASE_DIR / 'hormoniq.db'}"
    # If unset a random key is generated per process (sessions then reset on restart).
    secret_key: str = ""
    access_token_minutes: int = 60 * 8
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    auto_create_tables: bool = True  # dev convenience; production should run `alembic upgrade head`

    storage_backend: str = "local"  # local | s3
    storage_dir: str = str(BASE_DIR / "storage")
    s3_bucket: str = ""
    s3_endpoint_url: str = ""
    s3_region: str = ""
    max_upload_mb: int = 10

    model_dir: str = str(BASE_DIR / "model_store")  # drop trained checkpoints here (see docs/MODEL_INTEGRATION.md)

    demo_mode: bool = True  # enables /api/auth/demo-login and synthetic data seeding
    seed_demo_on_startup: bool = True
    # Password reset: no email service is bundled. In dev the reset token can be returned in the API response.
    dev_return_reset_token: bool = True
    reset_token_minutes: int = 30

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    if not s.secret_key:
        s.secret_key = secrets.token_urlsafe(48)
    return s
