# Broker playbooks

Each YAML file in `brokers/` describes how Piiwipe searches and opts out of one site.

## Conventions

| Field | Meaning |
|-------|---------|
| `id` | Stable slug (DB primary key) |
| `enabled` | Synced into SQLite on startup |
| `priority` | Higher = more important in full scans |
| `countries` | ISO markets, e.g. `["US"]`, `["CA"]`, or `["US","CA"]`. Empty = all markets |
| `legal_basis` | `ccpa`, `pipeda`, `gdpr`, `generic`, or `site_policy` |
| `has_captcha` | Prefer CapSolver or human queue |
| `search.steps` / `opt_out.steps` | Step runner actions |

Files starting with `_` (e.g. `_example.yaml`) are **templates only** and are not loaded.

## Markets (US + Canada)

Full scans match **profile address countries** to broker `countries`:

- US-only address → US-tagged brokers (+ multi-market + empty)
- CA-only address → CA-tagged brokers (+ multi-market + empty)
- Both (e.g. current US + past Canada) → union of both sets
- No address yet → every enabled broker

Household tip: give each person their real addresses (including former Canadian cities for a CA resident living in the US) so continuous scans cover the right markets.

## Reality check

People-search DOMs and CAPTCHAs change constantly. These playbooks encode:

1. **Official opt-out URLs** (highest value)
2. Best-effort search entry points
3. **Human fallback** when automation cannot finish

When a site breaks: update selectors, bump `version`, open a PR.

## Adding a broker

1. Copy `_example.yaml` → `brokers/mybroker.yaml`
2. Fill `id`, `countries`, URLs, steps
3. Validate: `pytest backend/tests/test_playbook_loader.py -q`
4. Restart API or `POST /api/brokers/sync`

## Enabled by default

- **US** high-value people-search set
- **Canada** Canada411 + supporting CA directory / reverse-lookup playbooks
- `manual_optout` (both markets) and `example_com` (demo)

Disable any broker in the YAML (`enabled: false`) and re-sync if you do not want it scanned.
