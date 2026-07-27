# Unraid Community Apps readiness

## Template

- File: [`unraid/piiwipe.xml`](unraid/piiwipe.xml)
- Image: `ghcr.io/johncjensen/piiwipe:latest`
- Volume: `/mnt/user/appdata/piiwipe` → `/data`
- Extra: `--shm-size=1g` (required for Chromium)

## Pre-submit checklist

- [ ] GHCR image builds and runs on `linux/amd64`
- [ ] WebUI loads at mapped port (default host `18080`)
- [ ] With empty `PIIWIPE_AUTH_PASSWORD`, UI is usable on LAN
- [ ] With password set, login works and API returns 401 without token
- [ ] Playwright: set `PIIWIPE_DRY_RUN=false` and install browsers in image (production Dockerfile)
- [ ] Icon: `deploy/unraid/icon.svg` (convert to PNG for CA if required)
- [ ] Support link points at GitHub repo issues
- [ ] Overview text mentions personal-use / local PII only
- [ ] No secrets baked into the image

## Recommended defaults for CA users

| Variable | Default | Notes |
|----------|---------|--------|
| Auth password | empty | Prompt users to set if reverse-proxied |
| Dry run | false | true only for testing without browsers |
| Evidence retention | 90 | Days |
| Browser concurrency | 2 | Fine for 16–32 GB hosts |

## Publish flow

1. Tag release: `git tag v1.0.0 && git push origin v1.0.0`
2. GitHub Action `publish-ghcr.yml` builds production image
3. Import XML into Community Apps (private CA feed or official submission)

## Support blurb

Piiwipe is a **personal** data-broker removal tool. It is not multi-tenant SaaS.
All profiles stay on the Unraid host. Automation may require human CAPTCHA completion.
