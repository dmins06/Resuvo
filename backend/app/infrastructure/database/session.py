from collections.abc import Generator
from typing import Any

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config.settings import get_settings


class Base(DeclarativeBase):
    """SQLAlchemy 2.0 declarative base class."""


def _attach_sqlite_pragmas(target_engine: Engine, database_url: str) -> None:
    """Ensure SQLite enforces foreign key constraints consistently with PostgreSQL."""
    if not database_url.startswith("sqlite"):
        return

    @event.listens_for(target_engine, "connect")
    def _set_sqlite_pragma(dbapi_connection: Any, _connection_record: Any) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def _create_configured_engine(database_url: str) -> Engine:
    connect_args: dict[str, Any] = {}
    if database_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False

    new_engine = create_engine(
        database_url,
        connect_args=connect_args,
        pool_pre_ping=True,
    )
    _attach_sqlite_pragmas(new_engine, database_url)
    return new_engine


engine: Engine = _create_configured_engine(get_settings().DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def configure_engine(database_url: str | None = None) -> tuple[Engine, sessionmaker[Session]]:
    """Reconfigure the global SQLAlchemy engine and session factory (useful for tests)."""
    global engine, SessionLocal
    resolved_url = database_url or get_settings().DATABASE_URL
    engine = _create_configured_engine(resolved_url)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    return engine, SessionLocal


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped SQLAlchemy session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db(target_engine: Engine | None = None) -> None:
    """Create all ORM-mapped tables in the configured database."""
    import app.infrastructure.database.models  # noqa: F401

    Base.metadata.create_all(bind=target_engine or engine)
