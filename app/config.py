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
    allow_sqlite_fallback: bool = field(
        default_factory=lambda: _parse_bool(os.getenv("ALLOW_SQLITE_FALLBACK"), False)
    )
    local_db_path: str = field(default_factory=lambda: os.getenv("LOCAL_DB_PATH", str(ROOT_DIR / "warmwindow.sqlite")))

    aws_region: str = field(default_factory=lambda: os.getenv("AWS_REGION", os.getenv("AWS_DEFAULT_REGION", "ap-south-1")))
    dynamodb_table_name: str = field(
        default_factory=lambda: os.getenv("DYNAMODB_TABLE_NAME", os.getenv("TABLE_NAME", "warmwindow"))
    )
    dynamodb_endpoint_url: str = field(default_factory=lambda: os.getenv("DYNAMODB_ENDPOINT_URL", "").strip())
    sandbox_ttl_hours: int = field(default_factory=lambda: int(os.getenv("SANDBOX_TTL_HOURS", "48")))

    # Fail closed in production when SESSION_SECRET is unset (checked by validate_production_config()).
    raw_session_secret: str = field(default_factory=lambda: os.getenv("SESSION_SECRET", "").strip())
    session_secret: str = field(
        default_factory=lambda: os.getenv("SESSION_SECRET", "").strip() or secrets.token_urlsafe(32)
    )
    session_secret_is_ephemeral: bool = field(default_factory=lambda: not bool(os.getenv("SESSION_SECRET", "").strip()))

    coordinator_access_code: str = field(default_factory=lambda: os.getenv("COORDINATOR_ACCESS_CODE", "").strip())

    cors_origins: List[str] = field(default_factory=lambda: _parse_origins(os.getenv("CORS_ORIGINS")))
    demo_mode: bool = field(default_factory=lambda: _parse_bool(os.getenv("DEMO_MODE"), True))
    weather_enabled: bool = field(default_factory=lambda: _parse_bool(os.getenv("WEATHER_ENABLED"), True))
    weather_timeout_seconds: float = field(default_factory=lambda: float(os.getenv("WEATHER_TIMEOUT_SECONDS", "4")))
    max_body_bytes: int = 16_384
    max_concurrent_lab_requests: int = 10

    def has_aws_credentials_or_role(self) -> bool:
        return bool(
            (os.getenv("AWS_ACCESS_KEY_ID") and os.getenv("AWS_SECRET_ACCESS_KEY"))
            or os.getenv("AWS_LAMBDA_FUNCTION_NAME")
            or os.getenv("AWS_CONTAINER_CREDENTIALS_RELATIVE_URI")
            or os.getenv("AWS_WEB_IDENTITY_TOKEN_FILE")
            or os.getenv("AWS_PROFILE")
        )

    def resolved_database_mode(self) -> str:
        """Select storage mode honestly. Prefers DynamoDB whenever AWS credentials or a role exist."""
        if self.database_mode in ("dynamodb", "dynamodb_local", "local_adapter"):
            return self.database_mode
        if self.dynamodb_endpoint_url:
            return "dynamodb_local"
        if self.has_aws_credentials_or_role():
            return "dynamodb"
        return "local_adapter"

    def validate_for_startup(self, resolved_mode: str) -> None:
        """Fail closed in production rather than silently running insecurely or on ephemeral SQLite."""
        if self.app_env != "production":
            return
        if not self.raw_session_secret:
            raise RuntimeError(
                "SESSION_SECRET must be set when APP_ENV=production. "
                "Generate one with: python -c \"import secrets; print(secrets.token_urlsafe(48))\""
            )
        if resolved_mode == "local_adapter" and not self.allow_sqlite_fallback:
            raise RuntimeError(
                "Refusing to start in APP_ENV=production on the local SQLite adapter. "
                "Set DATABASE_MODE=dynamodb with valid AWS credentials and DYNAMODB_TABLE_NAME, "
                "or set ALLOW_SQLITE_FALLBACK=true explicitly for a temporary staging deploy only."
            )


settings = Settings()
