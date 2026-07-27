# Broker playbooks

Each YAML file in `brokers/` describes how Piiwipe searches and opts out of one site.

## Conventions

| Field | Meaning |
|-------|---------|
| `id` | Stable slug (DB primary key) |
| `enabled` | Synced into SQLite on startup |
| `priority` | Higher = more important in full scans |
| `has_captcha` | Prefer CapSolver or human queue |
| `search.steps` / `opt_out.steps` | Step runner actions |

Files starting with `_` (e.g. `_example.yaml`) are **templates only** and are not loaded.

## Reality check

People-search DOMs and CAPTCHAs change constantly. These playbooks encode:

1. **Official opt-out URLs** (highest value)
2. Best-effort search entry points
3. **Human fallback** when automation cannot finish

When a site breaks: update selectors, bump `version`, open a PR.

## Adding a broker

1. Copy `_example.yaml` → `brokers/mybroker.yaml`
2. Fill `id`, URLs, steps
3. Validate: `pytest backend/tests/test_playbook_loader.py -q`
4. Restart API or `POST /api/brokers/sync`

## Enabled by default

High-value US people-search set plus `manual_optout` and `example_com` (demo).
Disable any broker in the YAML (`enabled: false`) and re-sync if you do not want it scanned.
