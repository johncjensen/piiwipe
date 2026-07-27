
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.config import get_settings
from app.db import get_engine
from app.services.auth import create_session_token, verify_session_token
from app.services.crypto_pii import decrypt_value_json, encrypt_value_json, reset_crypto_cache
from app.services.retention import purge_evidence


def test_session_token_roundtrip(monkeypatch):
    monkeypatch.setenv("PIIWIPE_AUTH_PASSWORD", "s3cret")
    get_settings.cache_clear()
    token = create_session_token()
    assert verify_session_token(token)
    assert not verify_session_token("garbage")
    get_settings.cache_clear()


def test_encryption_roundtrip(monkeypatch):
    key = Fernet.generate_key().decode()
    monkeypatch.setenv("PIIWIPE_ENCRYPTION_KEY", key)
    reset_crypto_cache()
    get_settings.cache_clear()
    enc = encrypt_value_json({"value": "secret@example.invalid", "x": 1})
    assert "_enc" in enc
    plain = decrypt_value_json(enc)
    assert plain["value"] == "secret@example.invalid"
    reset_crypto_cache()
    get_settings.cache_clear()


def test_auth_blocks_without_token(client: TestClient, monkeypatch, tmp_path):
    # Reconfigure settings with auth — need new client behavior via monkeypatch
    # Existing client already started; call auth helpers via env + middleware uses get_settings
    monkeypatch.setenv("PIIWIPE_AUTH_PASSWORD", "test-pass-xyz")
    get_settings.cache_clear()

    r = client.get("/api/profiles")
    assert r.status_code == 401

    r = client.get("/api/auth/status")
    assert r.status_code == 200
    assert r.json()["auth_required"] is True
    assert r.json()["authenticated"] is False

    r = client.post("/api/auth/login", json={"password": "wrong"})
    assert r.status_code == 401

    r = client.post("/api/auth/login", json={"password": "test-pass-xyz"})
    assert r.status_code == 200
    token = r.json()["token"]

    r = client.get("/api/profiles", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200

    get_settings.cache_clear()


def test_encrypted_identifiers_via_api(client: TestClient, monkeypatch):
    key = Fernet.generate_key().decode()
    monkeypatch.setenv("PIIWIPE_ENCRYPTION_KEY", key)
    reset_crypto_cache()
    get_settings.cache_clear()

    r = client.post(
        "/api/profiles",
        json={
            "display_name": "Enc User",
            "is_primary": True,
            "identifiers": [
                {"kind": "email", "value_json": {"value": "hidden@example.invalid"}},
            ],
        },
    )
    assert r.status_code == 201
    body = r.json()
    assert body["identifiers"][0]["value_json"]["value"] == "hidden@example.invalid"

    # Raw DB should be encrypted
    from sqlmodel import select

    from app.models.tables import ProfileIdentifier

    with Session(get_engine()) as session:
        row = session.exec(select(ProfileIdentifier)).first()
        assert row is not None
        assert "_enc" in (row.value_json or {})

    reset_crypto_cache()
    get_settings.cache_clear()


def test_exposure_history(client: TestClient):
    client.post(
        "/api/profiles",
        json={"display_name": "Chart Me", "is_primary": True},
    )
    r = client.get("/api/dashboard/exposure?days=30")
    assert r.status_code == 200
    body = r.json()
    assert body["profile_id"]
    assert len(body["points"]) >= 1
    assert "score" in body["points"][0]


def test_retention_purge(client: TestClient, tmp_path, monkeypatch):
    monkeypatch.setenv("PIIWIPE_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("PIIWIPE_EVIDENCE_RETENTION_DAYS", "1")
    get_settings.cache_clear()
    from app.config import get_settings as gs

    gs.cache_clear()
    settings = gs()
    settings.ensure_dirs()
    old = settings.evidence_dir / "2000-01-01" / "x"
    old.mkdir(parents=True)
    (old / "a.txt").write_text("old", encoding="utf-8")
    removed = purge_evidence(days=1)
    assert removed >= 1
    assert not old.exists()
    get_settings.cache_clear()


def test_system_settings(client: TestClient):
    r = client.get("/api/settings/system")
    assert r.status_code == 200
    body = r.json()
    assert "version" in body
    assert "evidence_retention_days" in body
