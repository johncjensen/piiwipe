from pathlib import Path

import pytest

from app.engine.playbook_loader import PlaybookLoader

ROOT = Path(__file__).resolve().parents[2]
PLAYBOOKS = ROOT / "playbooks"


def test_load_manual_optout():
    loader = PlaybookLoader(PLAYBOOKS)
    playbooks = loader.load_all(validate=True)
    ids = {p.id for p in playbooks}
    assert "manual_optout" in ids
    assert "example_broker" not in ids  # _example.yaml excluded
    assert "canada411" in ids
    by_id = {p.id: p for p in playbooks}
    assert "CA" in by_id["canada411"].countries
    assert "US" in by_id["manual_optout"].countries
    assert "CA" in by_id["manual_optout"].countries
    assert by_id["canada411"].legal_basis == "pipeda"


def test_example_validates_when_loaded_directly():
    loader = PlaybookLoader(PLAYBOOKS)
    example = PLAYBOOKS / "brokers" / "_example.yaml"
    pb = loader.load_file(example, validate=True)
    assert pb.id == "example_broker"
    assert pb.has_captcha is True


def test_invalid_playbook_raises(tmp_path: Path):
    schema_dir = tmp_path / "schemas"
    schema_dir.mkdir()
    # Minimal copy of real schema path expectation
    import shutil

    shutil.copy(PLAYBOOKS / "schemas" / "playbook.schema.json", schema_dir / "playbook.schema.json")
    brokers = tmp_path / "brokers"
    brokers.mkdir()
    bad = brokers / "bad.yaml"
    bad.write_text("name: missing id\nversion: '1'\n", encoding="utf-8")

    loader = PlaybookLoader(tmp_path)
    with pytest.raises(ValueError, match="Invalid playbook"):
        loader.load_file(bad, validate=True)
