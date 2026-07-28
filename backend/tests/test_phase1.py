from fastapi.testclient import TestClient


def test_onboarding_and_letter_and_actions(client: TestClient):
    status = client.get("/api/onboarding/status").json()
    assert status["profiles_count"] == 0
    assert status["complete"] is False

    r = client.post(
        "/api/onboarding/complete",
        json={
            "display_name": "Jordan Demo",
            "full_name": "Jordan Demo",
            "email": "jordan@example.invalid",
            "phone": "+15555550199",
            "aliases": ["J. Demo"],
            "addresses": [
                {
                    "street": "1 Test Ave",
                    "city": "Austin",
                    "state": "TX",
                    "zip": "78701",
                    "is_current": True,
                }
            ],
            "is_primary": True,
        },
    )
    assert r.status_code == 201
    profile = r.json()
    assert len(profile["identifiers"]) >= 4
    profile_id = profile["id"]

    assert client.get("/api/onboarding/status").json()["complete"] is True

    templates = client.get("/api/legal/templates").json()
    assert {t["id"] for t in templates} >= {"ccpa", "pipeda", "gdpr", "generic"}

    listing = client.post(
        "/api/listings",
        json={
            "profile_id": profile_id,
            "broker_id": "manual_optout",
            "external_url": "https://example.com/x",
            "match_confidence": 0.9,
        },
    ).json()
    listing_id = listing["id"]

    letter = client.post(
        "/api/legal/generate",
        json={
            "template_id": "ccpa",
            "profile_id": profile_id,
            "listing_id": listing_id,
        },
    )
    assert letter.status_code == 200
    body = letter.json()["body"]
    assert "Jordan Demo" in body
    assert "California Consumer Privacy Act" in body
    assert "https://example.com/x" in body

    action = client.post(
        f"/api/listings/{listing_id}/actions",
        json={"action": "mark_submitted", "notes": "Mailed letter"},
    )
    assert action.status_code == 200
    assert action.json()["status"] == "opt_out_submitted"
    assert action.json()["next_recheck_at"] is not None

    action = client.post(
        f"/api/listings/{listing_id}/actions",
        json={"action": "mark_removed"},
    )
    assert action.json()["status"] == "removed"

    audit = client.get("/api/audit?limit=20").json()
    actions = {e["action"] for e in audit}
    assert "onboarding.completed" in actions
    assert "legal.letter_generated" in actions
    assert "listing.quick_action" in actions
