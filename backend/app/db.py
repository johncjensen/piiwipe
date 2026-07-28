from collections.abc import Generator

from sqlalchemy import event
from sqlmodel import Session, SQLModel, create_engine

from app.config import get_settings

_engine = None


def reset_engine() -> None:
    """Drop the cached engine (tests only)."""
    global _engine
    if _engine is not None:
        _engine.dispose()
    _engine = None


def set_engine(engine) -> None:
    """Install a pre-built engine (tests only)."""
    global _engine
    reset_engine()
    _engine = engine


def get_engine():
    global _engine
    if _engine is None:
        settings = get_settings()
        settings.ensure_dirs()
        _engine = create_engine(
            settings.database_url,
            connect_args={"check_same_thread": False},
            echo=settings.debug,
        )

        @event.listens_for(_engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, connection_record):  # noqa: ARG001
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA busy_timeout=5000")
            cursor.close()

    return _engine


def init_db() -> None:
    # Import models so metadata is registered
    from app import models  # noqa: F401

    engine = get_engine()
    SQLModel.metadata.create_all(engine)
    _migrate_sqlite_schema(engine)


def _migrate_sqlite_schema(engine) -> None:
    """Lightweight additive migrations for existing SQLite volumes (Unraid)."""
    from sqlalchemy import inspect, text

    inspector = inspect(engine)
    if "brokers" not in inspector.get_table_names():
        return
    cols = {c["name"] for c in inspector.get_columns("brokers")}
    if "countries_json" not in cols:
        with engine.begin() as conn:
            # SQLite JSON affinity; store as TEXT compatible with SQLAlchemy JSON
            conn.execute(text("ALTER TABLE brokers ADD COLUMN countries_json JSON DEFAULT '[]'"))


def get_session() -> Generator[Session, None, None]:
    with Session(get_engine()) as session:
        yield session
