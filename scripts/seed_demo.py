#!/usr/bin/env python3
"""Seed demo data (no real PII) against a running API or local DB.

Usage (API):
  python scripts/seed_demo.py --base-url http://127.0.0.1:8000
"""

from __future__ import annotations

import argparse
import sys

import httpx


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed Piiwipe demo data")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    base = args.base_url.rstrip("/")

    with httpx.Client(base_url=base, timeout=30.0) as client:
        health = client.get("/api/health")
        health.raise_for_status()
        print("health:", health.json())

        client.post("/api/brokers/sync").raise_for_status()

        profile = client.post(
            "/api/profiles",
            json={
                "display_name": "Demo User",
                "is_primary": True,
                "notes": "Synthetic profile for local testing — not real PII",
                "identifiers": [
                    {"kind": "full_name", "value_json": {"value": "Demo User"}},
                    {"kind": "alias", "value_json": {"value": "D. User"}},
                    {"kind": "email", "value_json": {"value": "demo@example.invalid"}},
                    {
                        "kind": "phone",
                        "value_json": {"value": "+15555550100", "e164": "+15555550100"},
                    },
                    {
                        "kind": "address",
                        "value_json": {
                            "street": "123 Demo St",
                            "city": "Springfield",
                            "state": "IL",
                            "zip": "62701",
                            "country": "US",
                        },
                        "is_current": True,
                    },
                ],
            },
        )
        profile.raise_for_status()
        profile_id = profile.json()["id"]
        print("created profile:", profile_id)

        listing = client.post(
            "/api/listings",
            json={
                "profile_id": profile_id,
                "broker_id": "manual_optout",
                "external_url": "https://example.com/people/demo-user",
                "match_confidence": 0.88,
                "matched_fields_json": {"name": True, "city": True},
                "create_human_task": True,
                "notes": "Demo listing",
            },
        )
        listing.raise_for_status()
        print("created listing:", listing.json()["id"])

        summary = client.get("/api/dashboard/summary")
        summary.raise_for_status()
        print("dashboard:", summary.json())

    print("Done. Open the UI and check Dashboard + Tasks.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
