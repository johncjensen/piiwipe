from fastapi.testclient import TestClient


def test_health(client: TestClient):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["playbooks_loaded"] >= 1


def test_profile_crud_and_dashboard_slice(client: TestClient):
    r = client.post(
        "/api/profiles",
        json={
            "display_name": "Alex Example",
            "is_primary": True,
            "identifiers": [
                {"kind": "full_name", "value_json": {"value": "Alex Example"}},
                {"kind": "email", "value_json": {"value": "alex@example.com"}},
            ],
        },
    )
    assert r.status_code == 201
    profile = r.json()
    assert profile["display_name"] == "Alex Example"
    assert len(profile["identifiers"]) == 2
    profile_id = profile["id"]

    r = client.post(
        "/api/listings",
        json={
            "profile_id": profile_id,
            "broker_id": "manual_optout",
            "external_url": "https://example.com/listing/1",
            "match_confidence": 0.92,
            "create_human_task": True,
        },
    )
    assert r.status_code == 201

    r = client.get("/api/dashboard/summary")
    assert r.status_code == 200
    summary = r.json()
    assert summary["profiles_count"] == 1
    assert summary["active_listings"] == 1
    assert summary["human_required_open"] == 1
    assert summary["exposure_score"] < 100

    tasks = client.get("/api/tasks?open_only=true").json()
    assert len(tasks) == 1
    task_id = tasks[0]["id"]

    r = client.post(
        f"/api/tasks/{task_id}/resolve",
        json={"status": "done", "resolution_notes": "opted out"},
    )
    assert r.status_code == 200
    assert r.json()["status"] == "done"
