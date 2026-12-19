"""Environment-based configuration for WarmWindow 2.0."""
from __future__ import annotations

import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path
from typing import List

from dotenv import load_dotenv

load_dotenv()

ROOT_DIR = Path(__file__).resolve().parent.parent


def _parse_bool(value: str | None, default: bool) -> bool:
    if value is None or value == "":
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


def _parse_origins(value: str | None) -> List[str]:
    if not value:
        return []
    return [o.strip() for o in value.split(",") if o.strip()]


@dataclass(frozen=True)
class Settings:
    app_env: str = field(default_factory=lambda: os.getenv("APP_ENV", "development").strip().lower())
    host: str = field(default_factory=lambda: os.getenv("HOST", "0.0.0.0" if os.getenv("PORT") else "127.0.0.1"))
    port: int = field(default_factory=lambda: int(os.getenv("PORT", "8000")))

    # Storage mode: auto | dynamodb | dynamodb_local | local_adapter
    database_mode: str = field(default_factory=lambda: os.getenv("DATABASE_MODE", "auto").strip().lower())
    local_db_path: str = field(default_factory=lambda: os.getenv("LOCAL_DB_PATH", str(ROOT_DIR / "warmwindow.sqlite")))

    aws_region: str = field(default_factory=lambda: os.getenv("AWS_REGION", os.getenv("AWS_DEFAULT_REGION", "ap-south-1")))
    dynamodb_table_name: str = field(
        default_factory=lambda: os.getenv("DYNAMODB_TABLE_NAME", os.getenv("TABLE_NAME", "warmwindow-winter-hacks"))
    )
    dynamodb_endpoint_url: str = field(default_factory=lambda: os.getenv("DYNAMODB_ENDPOINT_URL", "").strip())

    # Secrets — never hardcoded production values. Generates an ephemeral secret if omitted in dev.
    session_secret: str = field(
        default_factory=lambda: os.getenv("SESSION_SECRET", "").strip() or secrets.token_urlsafe(32)
    )
    session_secret_is_ephemeral: bool = field(default_factory=lambda: not bool(os.getenv("SESSION_SECRET", "").strip()))

    # Optional passcode for global / non-demo coordinator routes.
    # Isolated judge demo sessions can unlock coordinator mode strictly inside their own sandbox session.
    coordinator_access_code: str = field(default_factory=lambda: os.getenv("COORDINATOR_ACCESS_CODE", "").strip())

    cors_origins: List[str] = field(default_factory=lambda: _parse_origins(os.getenv("CORS_ORIGINS")))
    demo_mode: bool = field(default_factory=lambda: _parse_bool(os.getenv("DEMO_MODE"), True))
    weather_enabled: bool = field(default_factory=lambda: _parse_bool(os.getenv("WEATHER_ENABLED"), True))
    weather_timeout_seconds: float = field(default_factory=lambda: float(os.getenv("WEATHER_TIMEOUT_SECONDS", "4")))
    max_body_bytes: int = 16_384
    max_concurrent_lab_requests: int = 10

    def resolved_database_mode(self) -> str:
        """Determine the active storage mode honestly without mislabelling local adapters."""
        if self.database_mode in ("dynamodb", "dynamodb_local", "local_adapter"):
            return self.database_mode
        if self.dynamodb_endpoint_url:
            return "dynamodb_local"
        has_aws_table = bool(os.getenv("DYNAMODB_TABLE_NAME") or os.getenv("TABLE_NAME"))
        has_aws_creds = bool(
            (os.getenv("AWS_ACCESS_KEY_ID") and os.getenv("AWS_SECRET_ACCESS_KEY"))
            or os.getenv("AWS_LAMBDA_FUNCTION_NAME")
            or os.getenv("AWS_CONTAINER_CREDENTIALS_RELATIVE_URI")
            or os.getenv("AWS_WEB_IDENTITY_TOKEN_FILE")
        )
        if has_aws_table and has_aws_creds:
            return "dynamodb"
        return "local_adapter"


settings = Settings()
