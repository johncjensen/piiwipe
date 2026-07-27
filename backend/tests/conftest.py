from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine
from sqlmodel.pool import StaticPool

from app.config import get_settings
from app.db import get_session, reset_engine, set_engine
from app.main import api, app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    """Isolated TestClient with in-memory DB and playbooks seeded."""
    get_settings.cache_clear()
    reset_engine()
    monkeypatch.setenv("PIIWIPE_DATA_DIR", str(tmp_path))
    monkeypatch.setenv(
        "PIIWIPE_PLAYBOOKS_DIR",
        str(Path(__file__).resolve().parents[2] / "playbooks"),
    )
    # Tests never launch Chromium; exercise the dry-run automation path.
    monkeypatch.setenv("PIIWIPE_DRY_RUN", "true")
    monkeypatch.setenv("PIIWIPE_AUTOMATION_ENABLED", "true")
    monkeypatch.setenv("PIIWIPE_SCHEDULER_ENABLED", "false")
    get_settings.cache_clear()

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    from app import models  # noqa: F401

    SQLModel.metadata.create_all(engine)
    set_engine(engine)

    def _session():
        with Session(engine) as session:
            yield session

    # Mounted sub-app needs its own overrides
    app.dependency_overrides[get_session] = _session
    api.dependency_overrides[get_session] = _session

    with TestClient(app) as c:
        from app.engine.playbook_loader import PlaybookLoader
        from app.services.brokers_sync import sync_brokers_from_playbooks

        with Session(engine) as session:
            sync_brokers_from_playbooks(
                session, PlaybookLoader(get_settings().playbooks_dir)
            )
        yield c

    app.dependency_overrides.clear()
    api.dependency_overrides.clear()
    reset_engine()
    get_settings.cache_clear()
