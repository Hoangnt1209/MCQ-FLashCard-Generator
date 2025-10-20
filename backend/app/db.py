"""Database connection and session management."""

from __future__ import annotations

import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from typing import Any

from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlalchemy.pool import NullPool
from sqlmodel import Session, SQLModel, create_engine

from app.core.config import get_settings

_engine: Engine | None = None


def _configure_sqlite(dbapi_connection: Any, _: Any) -> None:
    """Apply SQLite pragmas to improve concurrency and reduce lock errors."""
    if not isinstance(dbapi_connection, sqlite3.Connection):  # pragma: no cover - safety
        return

    cursor = dbapi_connection.cursor()
    try:
        try:
            cursor.execute("PRAGMA journal_mode=WAL;")
        except sqlite3.OperationalError:
            # When the database is already locked by another process the WAL
            # mode pragma can fail; ignore and continue with the defaults.
            pass
        cursor.execute("PRAGMA synchronous=NORMAL;")
        cursor.execute("PRAGMA busy_timeout=60000;")
    finally:
        cursor.close()


def get_engine() -> Engine:
    """Get or create the database engine."""
    global _engine
    if _engine is None:
        settings = get_settings()
        engine_kwargs: dict[str, Any] = {"echo": False}

        if settings.database_url.startswith("sqlite"):
            engine_kwargs["connect_args"] = {
                "check_same_thread": False,
                "timeout": 60,
            }
            engine_kwargs["poolclass"] = NullPool

        _engine = create_engine(settings.database_url, **engine_kwargs)

        if settings.database_url.startswith("sqlite"):
            event.listen(_engine, "connect", _configure_sqlite)

    return _engine


def init_db() -> None:
    """Initialise database tables."""
    # Ensure models are imported so SQLModel metadata is populated.
    from app import models  # noqa: F401

    engine = get_engine()
    SQLModel.metadata.create_all(engine)


def get_session() -> Generator[Session, None, None]:
    """Dependency helper for FastAPI routes."""
    engine = get_engine()
    with Session(engine) as session:
        yield session


@contextmanager
def session_scope() -> Generator[Session, None, None]:
    """Context manager for background tasks and scripts."""
    engine = get_engine()
    with Session(engine) as session:
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
