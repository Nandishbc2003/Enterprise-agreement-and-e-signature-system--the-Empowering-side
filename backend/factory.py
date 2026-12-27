"""Build the application service for SQLite or PostgreSQL."""
from __future__ import annotations

from pathlib import Path

from backend.config import ROOT, Settings
from backend.services.core import AppService


def sqlite_path_from_url(database_url: str) -> str:
    if database_url.startswith("sqlite:///./"):
        return str(ROOT / database_url.replace("sqlite:///./", "", 1))
    if database_url.startswith("sqlite:///"):
        return database_url.replace("sqlite:///", "", 1)
    if database_url.startswith("sqlite://"):
        return database_url.replace("sqlite://", "", 1)
    return database_url


def get_service(settings: Settings | None = None, initialize: bool = True) -> AppService:
    settings = settings or Settings.from_env()
    if settings.database_url.startswith("sqlite"):
        from backend.repositories.sqlite_repo import SQLiteRepository
        repo = SQLiteRepository(sqlite_path_from_url(settings.database_url))
    else:
        from backend.database import create_all, make_session_factory
        from backend.repositories.sqlalchemy_repo import SQLAlchemyRepository
        create_all(settings.database_url)
        session_factory, _engine = make_session_factory(settings.database_url)
        repo = SQLAlchemyRepository(session_factory)
    service = AppService(repo, settings)
    if initialize:
        service.initialize()
    return service
