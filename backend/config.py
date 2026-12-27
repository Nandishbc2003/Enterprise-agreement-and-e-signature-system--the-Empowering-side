"""Environment configuration. Secrets are read from environment variables only."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_dotenv() -> None:
    env_file = ROOT / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


@dataclass
class Settings:
    app_env: str = "development"
    app_name: str = "Agreement Management System"
    database_url: str = "sqlite:///./storage/app.db"
    secret_key: str = "change-me-in-production"
    jwt_secret: str = "change-me-in-production"
    jwt_expire_minutes: int = 15
    refresh_expire_days: int = 7
    session_idle_minutes: int = 30
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_use_tls: bool = True
    email_from: str = "no-reply@example.com"
    frontend_url: str = "http://localhost:8501"
    backend_url: str = "http://localhost:8000"
    storage_bucket: str = ""
    storage_access_key: str = ""
    storage_secret_key: str = ""
    storage_dir: str = "storage"
    support_contact: str = "support@example.com"
    default_timezone: str = "Asia/Kolkata"
    location_policy: str = "optional"  # disabled, optional, required
    max_upload_mb: int = 10
    cors_origins: str = "http://localhost:8501"

    @classmethod
    def from_env(cls) -> "Settings":
        load_dotenv()
        def get(name, default=""):
            return os.getenv(name, default)
        return cls(
            app_env=get("APP_ENV", "development"),
            app_name=get("APP_NAME", "Agreement Management System"),
            database_url=get("DATABASE_URL", "sqlite:///./storage/app.db"),
            secret_key=get("SECRET_KEY", "change-me-in-production"),
            jwt_secret=get("JWT_SECRET", get("SECRET_KEY", "change-me-in-production")),
            jwt_expire_minutes=int(get("JWT_EXPIRE_MINUTES", "15")),
            refresh_expire_days=int(get("REFRESH_EXPIRE_DAYS", "7")),
            session_idle_minutes=int(get("SESSION_IDLE_MINUTES", "30")),
            smtp_host=get("SMTP_HOST"),
            smtp_port=int(get("SMTP_PORT", "587")),
            smtp_username=get("SMTP_USERNAME"),
            smtp_password=get("SMTP_PASSWORD"),
            smtp_use_tls=get("SMTP_USE_TLS", "true").lower() == "true",
            email_from=get("EMAIL_FROM", "no-reply@example.com"),
            frontend_url=get("FRONTEND_URL", "http://localhost:8501"),
            backend_url=get("BACKEND_URL", "http://localhost:8000"),
            storage_bucket=get("STORAGE_BUCKET"),
            storage_access_key=get("STORAGE_ACCESS_KEY"),
            storage_secret_key=get("STORAGE_SECRET_KEY"),
            storage_dir=get("STORAGE_DIR", "storage"),
            support_contact=get("SUPPORT_CONTACT", "support@example.com"),
            default_timezone=get("DEFAULT_TIMEZONE", "Asia/Kolkata"),
            location_policy=get("LOCATION_POLICY", "optional").lower(),
            max_upload_mb=int(get("MAX_UPLOAD_MB", "10")),
            cors_origins=get("CORS_ORIGINS", "http://localhost:8501"),
        )

    @property
    def email_configured(self) -> bool:
        return bool(self.smtp_host and self.email_from)

    def validate_production(self) -> list:
        problems = []
        if self.app_env == "production":
            if self.secret_key == "change-me-in-production":
                problems.append("SECRET_KEY must be changed in production")
            if self.jwt_secret == "change-me-in-production":
                problems.append("JWT_SECRET must be changed in production")
            if self.database_url.startswith("sqlite"):
                problems.append("Use PostgreSQL in production")
            if not self.frontend_url.startswith("https://"):
                problems.append("FRONTEND_URL must use HTTPS in production")
        return problems
