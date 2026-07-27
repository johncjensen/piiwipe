import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.db import get_engine
from app.models.enums import JobStatus, JobType
from app.models.tables import Job
from app.services.automation import process_job


@pytest.mark.asyncio
async def test_dry_run_search_creates_listing_and_task(client: TestClient):
    # Create profile
    profile = client.post(
        "/api/onboarding/complete",
        json={
            "display_name": "Casey Dry",
            "full_name": "Casey Dry",
            "email": "casey@example.invalid",
        },
    ).json()
    profile_id = profile["id"]

    # Enqueue targeted search against demo playbook
    job = client.post(
        "/api/jobs/search",
        json={"profile_id": profile_id, "broker_id": "example_com"},
    ).json()
    assert job["status"] == "queued"
    job_id = job["id"]

    # Process outside scheduler (deterministic) — same engine as API
    with Session(get_engine()) as session:
        db_job = session.get(Job, job_id)
        assert db_job is not None
        db_job.status = JobStatus.running
        db_job.attempts = 1
        session.add(db_job)
        session.commit()
        session.refresh(db_job)
        finished = await process_job(session, db_job)

    assert finished.status in (JobStatus.succeeded, JobStatus.needs_human)

    listings = client.get("/api/listings").json()
    # dry-run extract invents a match
    assert any(li["broker_id"] == "example_com" for li in listings)

    tasks = client.get("/api/tasks?open_only=true").json()
    assert len(tasks) >= 1


@pytest.mark.asyncio
async def test_manual_optout_becomes_human_task(client: TestClient):
    profile = client.post(
        "/api/profiles",
        json={
            "display_name": "Manual Path",
            "is_primary": True,
            "identifiers": [{"kind": "full_name", "value_json": {"value": "Manual Path"}}],
        },
    ).json()
    listing = client.post(
        "/api/listings",
        json={
            "profile_id": profile["id"],
            "broker_id": "manual_optout",
            "external_url": "https://example.com/person/1",
            "match_confidence": 0.9,
        },
    ).json()

    job = client.post("/api/jobs/opt-out", json={"listing_id": listing["id"]}).json()
    with Session(get_engine()) as session:
        db_job = session.get(Job, job["id"])
        assert db_job is not None
        db_job.status = JobStatus.running
        db_job.attempts = 1
        session.add(db_job)
        session.commit()
        session.refresh(db_job)
        finished = await process_job(session, db_job)

    assert finished.status == JobStatus.needs_human
    assert finished.type == JobType.opt_out

    tasks = client.get("/api/tasks?open_only=true").json()
    assert any("Opt-out" in t["title"] or "opt-out" in t["title"].lower() for t in tasks)


def test_enqueue_full_scan(client: TestClient):
    client.post(
        "/api/profiles",
        json={"display_name": "Scan Me", "is_primary": True},
    )
    r = client.post("/api/jobs/scan", json={})
    assert r.status_code == 201
    body = r.json()
    assert body["type"] == "full_scan"
    assert body["status"] == "queued"
