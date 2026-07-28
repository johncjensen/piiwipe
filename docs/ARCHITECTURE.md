# Piiwipe Architecture (Phase 0 snapshot)

## Goals

- Personal-only, local-first data broker removal on Unraid
- Set-and-forget automation with human-in-the-loop fallback
- Modular YAML playbooks per broker

## Stack

| Layer | Choice |
|-------|--------|
| API | FastAPI + SQLModel |
| DB | SQLite WAL (`PIIWIPE_DATA_DIR/piiwipe.db`) |
| UI | SvelteKit + adapter-static, dark mode |
| Automation | Playwright (Phase 2) |
| Jobs | APScheduler (Phase 2) |
| Image | `ghcr.io/johncjensen/piiwipe` |

## Data model

Profiles → Identifiers; Brokers (from playbooks); Listings; Opt-out attempts; Jobs; Human tasks; Audit events; Exposure snapshots.

Exposure score **v1**:

```
100 - 15*high_conf_active - 8*medium_conf_active - 5*open_human_tasks - 3*pending_opt_outs
```

## Hard problems

- **Selector rot** — multi-selector steps, health checks, human queue + screenshots
- **CAPTCHA** — optional solver → else human task
- **Re-listings** — `next_recheck_at` + `relisted` status (Phase 2)

## Phases

0. Skeleton ✅  
1. Onboarding + legal templates + listing workflow ✅  
2. Playwright automation + jobs + notifications ✅  
3. Auth, encryption, exposure chart, retention, Unraid XML ✅  
4. Community Apps packaging + curated broker pack ✅ (v1.0.0)  

## Phase 3 security

- **Auth:** HMAC session token (Bearer + httpOnly cookie) when `PIIWIPE_AUTH_PASSWORD` set  
- **Encryption:** Fernet on `profile_identifiers.value_json` when `PIIWIPE_ENCRYPTION_KEY` set  
- **Retention:** daily purge of evidence dirs + old audit rows  

## Automation (Phase 2)

- **Job types:** `full_scan`, `targeted_search`, `opt_out`, `recheck`, `health_check`
- **Worker:** APScheduler interval poll (`PIIWIPE_JOB_POLL_SECONDS`)
- **Daily scan:** cron hour/minute env vars
- **Step runner:** YAML playbook steps → Playwright (or dry-run)
- **CAPTCHA:** CapSolver optional → else human task
- **Evidence:** `/data/evidence/YYYY-MM-DD/...`
- **Demo broker:** `example_com` (safe); real brokers = new YAML files  

## Markets (US + Canada)

- Playbooks declare `countries: ["US"]`, `["CA"]`, or both.
- Full scan derives each profile’s markets from **all address identifiers** (current + past).
- A broker is enqueued only when markets intersect (or either side is unrestricted).
- Geocode defaults to Nominatim `countrycodes=us,ca`.

## Legal letter templates

Stored in `backend/app/templates/legal/`:

- `ccpa.txt.j2` — CCPA/CPRA deletion request  
- `pipeda.txt.j2` — Canadian PIPEDA access / deletion request  
- `gdpr.txt.j2` — GDPR Arts. 15 & 17  
- `generic.txt.j2` — site-policy opt-out  

Generated via `POST /api/legal/generate` using profile identifiers + optional listing URL. Letters are produced locally; nothing is emailed automatically.  
