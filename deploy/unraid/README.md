# Unraid install

## Docker (manual)

1. Add container from `ghcr.io/johncjensen/piiwipe:latest`
2. Map port `18080` → `8000` (or your choice)
3. Map path `/mnt/user/appdata/piiwipe` → `/data`
4. Extra parameters: `--shm-size=1g`
5. Optional env from [`.env.example`](../../.env.example)

Or use the CA template: [`piiwipe.xml`](piiwipe.xml).

## First boot

1. Open WebUI
2. Complete **Onboarding**
3. **Brokers** → Sync playbooks (auto on startup)
4. **Jobs** → Full scan (or leave daily cron)
5. Clear **Tasks** when CAPTCHA / form steps need you

## Security

If the UI is reachable outside your LAN:

```
PIIWIPE_AUTH_PASSWORD=...
PIIWIPE_ENCRYPTION_KEY=...   # Fernet key — back it up
```
