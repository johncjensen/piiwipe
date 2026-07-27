import pytest

from app.engine.step_runner import run_steps


@pytest.mark.asyncio
async def test_dry_run_steps(tmp_path, monkeypatch):
    monkeypatch.setenv("PIIWIPE_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("PIIWIPE_DRY_RUN", "true")
    from app.config import get_settings

    get_settings.cache_clear()

    steps = [
        {"name": "go", "action": "goto", "url": "https://example.com"},
        {"name": "shot", "action": "screenshot"},
        {"name": "extract", "action": "extract"},
    ]
    result = await run_steps(
        steps,
        page=None,
        ctx={"full_name": "Ada Lovelace"},
        job_id="testjob",
        dry_run=True,
    )
    assert result.ok
    assert len(result.steps) == 3
    assert "dry_run_matches" in result.extracted


@pytest.mark.asyncio
async def test_human_step_stops(tmp_path, monkeypatch):
    monkeypatch.setenv("PIIWIPE_DATA_DIR", str(tmp_path))
    from app.config import get_settings

    get_settings.cache_clear()

    result = await run_steps(
        [{"name": "need_person", "action": "human", "message": "Do the thing"}],
        page=None,
        ctx={},
        dry_run=True,
    )
    assert not result.ok
    assert result.needs_human
    assert result.failed_step == "need_person"
