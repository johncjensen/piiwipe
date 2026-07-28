# Changelog

## 1.1.0 — Canada / multi-market household

- **Canada as a first-class market** next to the United States
- Address autocomplete: US + CA (provinces, postal codes), country selector
- Phone formatting labeled NANP (US / Canada +1)
- **PIPEDA** legal letter template for Canadian residents
- Broker playbooks tagged with `countries` (US / CA / both)
- Canadian brokers: Canada411, YP.ca, CA directory utility, 411-style reverse lookup
- Full scans match each profile’s address countries to broker markets (household US + CA profiles)
- Geocode default `PIIWIPE_GEOCODE_COUNTRY_CODES=us,ca`

## 1.0.0 — Phase 4 / first stable

- Curated broker playbooks (Spokeo, Whitepages, TPS, FPS, BeenVerified, …)
- Unraid Community Apps template + icon + install docs
- Onboarding: live US phone number formatting → E.164 storage
- Password auth, optional Fernet PII encryption, exposure chart, retention
- Playwright job engine, legal letters, dark SvelteKit dashboard

## 0.4.0 — Phase 3

- Auth, encryption, exposure history, retention, settings UI

## 0.3.0 — Phase 2

- Automation engine, jobs, notifications, demo playbook

## 0.2.0 — Phase 1

- Onboarding, legal letters, listing workflow, audit log

## 0.1.0 — Phase 0

- Skeleton: FastAPI + SvelteKit + SQLite + playbook loader
