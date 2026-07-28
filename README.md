# Piiwipe

**Personal data broker / people-search removal system** designed for Unraid “set it and forget it” operation.

All PII stays on your host. No multi-tenant cloud. Automation + human-in-the-loop when sites break.

> **v1.0.0** — production-ready personal tool: automation, curated playbooks, Unraid template, auth & encryption.

Image: [`ghcr.io/johncjensen/piiwipe`](https://ghcr.io/johncjensen/piiwipe) (published after first push to `main` with GHCR workflow).

![Piiwipe dashboard — exposure score, listings, and automation status](docs/images/dashboard-preview.jpg)

---

## Quick start (local)

### Prerequisites

- Python 3.12+
- Node.js 22+
- (Optional) Docker

### One command (API + UI)

From the repo root:

```bash
./scripts/dev.sh
```

Creates `.venv` and installs deps on first run, then starts:

- **API** → http://127.0.0.1:8000  (docs `/api/docs`)
- **UI** → http://127.0.0.1:5173  (proxies `/api` → backend)

Ctrl+C stops both.

### Seed demo data (no real PII)

```bash
source .venv/bin/activate
python scripts/seed_demo.py
```

Then open the dashboard — you should see a profile, listing, human task, and a reduced exposure score.

### Tests

```bash
source .venv/bin/activate
pytest -q
```

---

## Docker

**Production-like (after frontend build works in image):**

```bash
docker compose up --build
# http://localhost:18080
```

**Dev API container:**

```bash
docker compose -f docker-compose.dev.yml up --build
```

Unraid tips (later package phase):

- Map `/mnt/user/appdata/piiwipe` → `/data`
- Set `shm_size` ≈ 1GB when Playwright is enabled
- Env vars from `.env.example`

---

## Project layout

```
backend/app/     FastAPI + SQLModel + playbook loader
frontend/        SvelteKit dashboard (dark mode)
playbooks/       YAML broker playbooks + JSON Schema
deploy/          Unraid template (later)
.github/         CI + GHCR publish
```

---

## Architecture (short)

| Piece | Choice |
|-------|--------|
| API | FastAPI |
| DB | SQLite + WAL under `/data` |
| UI | SvelteKit (static, dark) |
| Jobs | APScheduler (Phase 2) |
| Browsers | Playwright (Phase 2) |
| Playbooks | Versioned YAML |

See the design discussion in the repo history / chat for the full ADR.

---

## Security notes

- Do not expose this UI to the public internet without auth (Phase 3 adds password).
- Treat the Unraid `/data` volume as sensitive.
- CapSolver / webhooks are optional and outbound-only.

---

## Features (v1.0)

- **Onboarding wizard** — household profiles (US + Canada); NANP phone formatting; free OSM address autocomplete
- **Legal letters** — CCPA / **PIPEDA** / GDPR / generic
- **Automation jobs** — Playwright playbooks, dry-run, CapSolver → human fallback
- **Curated brokers** — US people-search set + **Canada411** and other CA directories; full scans respect address markets
- **Password auth** — `PIIWIPE_AUTH_PASSWORD` (optional; empty = open LAN)
- **PII encryption** — optional Fernet on identifier values
- **Exposure chart** — score history on the dashboard
- **Retention** — auto-purge evidence/audit
- **Unraid** — `deploy/unraid/piiwipe.xml` + [Community Apps notes](deploy/COMMUNITY_APPS.md)

### Security (recommended for Unraid)

```bash
export PIIWIPE_AUTH_PASSWORD='choose-a-strong-password'
export PIIWIPE_ENCRYPTION_KEY="$(python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())')"
# store the key safely — losing it means encrypted identifiers cannot be read
```

### Playwright browsers (live automation)

```bash
source .venv/bin/activate
pip install -e .
playwright install chromium
```

## Roadmap status

| Phase | Status |
|-------|--------|
| 0 Skeleton | ✅ |
| 1 Onboarding + letters | ✅ |
| 2 Automation engine | ✅ |
| 3 Auth / encryption / retention | ✅ |
| 4 Unraid packaging + broker pack | ✅ v1.0.0 |

Ongoing: update playbook selectors as sites change; expand broker coverage.

---

## License

MIT — see [LICENSE](LICENSE).

**Personal use:** only manage removal of your own (or consented household) data.
