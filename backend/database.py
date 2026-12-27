"""SQLAlchemy engine and session factory for PostgreSQL or SQLite."""
from __future__ import annotations

try:
    from sqlalchemy import create_engine
    from sqlalchemy.orm import declarative_base, sessionmaker
    Base = declarative_base()
except Exception:  # Allows SQLite-only local mode to import configuration without SQLAlchemy installed.
    create_engine = None
    sessionmaker = None
    Base = None


def make_engine(database_url: str):
    if create_engine is None:
        raise RuntimeError("SQLAlchemy is not installed. Run pip install -r requirements.txt")
    kwargs = {"pool_pre_ping": True, "future": True}
    if database_url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    else:
        kwargs.update({"pool_size": 10, "max_overflow": 20, "pool_recycle": 1800})
    return create_engine(database_url, **kwargs)


def make_session_factory(database_url: str):
    engine = make_engine(database_url)
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True), engine


def create_all(database_url: str) -> None:
    if Base is None:
        raise RuntimeError("SQLAlchemy is not installed. Run pip install -r requirements.txt")
    from backend.models import core  # noqa: F401 - registers models
    engine = make_engine(database_url)
    Base.metadata.create_all(engine)
