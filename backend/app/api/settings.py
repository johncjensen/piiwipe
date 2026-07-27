from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session

from app import __version__
from app.config import get_settings
from app.db import get_session
from app.services.audit import log_event
from app.services.crypto_pii import derive_display_key_fingerprint
from app.services.retention import evidence_disk_usage, run_retention
from app.services.settings_store import get_setting, set_setting

router = APIRouter(prefix="/settings", tags=["settings"])

# Whitelist keys that may be set via API (never secrets)
ALLOWED_KEYS = {
    "onboarding_complete",
    "notify_monthly_summary",
    "default_legal_template",
    "scan_enabled",
}


class SettingRead(BaseModel):
    key: str
    value: Any


class SettingUpdate(BaseModel):
    value: Any


class SystemStatus(BaseModel):
    version: str
    auth_required: bool
    encryption_enabled: bool
    encryption_fingerprint: str | None
    automation_enabled: bool
    dry_run: bool
    scheduler_enabled: bool
    evidence_retention_days: int
    audit_retention_days: int
    evidence_bytes: int
    evidence_path: str
    browser_concurrency: int
    full_scan_cron: str


@router.get("/system", response_model=SystemStatus)
def system_status() -> SystemStatus:
    cfg = get_settings()
    usage = evidence_disk_usage()
    return SystemStatus(
        version=__version__,
        auth_required=cfg.auth_required,
        encryption_enabled=cfg.encryption_enabled,
        encryption_fingerprint=derive_display_key_fingerprint(),
        automation_enabled=cfg.automation_enabled,
        dry_run=cfg.dry_run,
        scheduler_enabled=cfg.scheduler_enabled,
        evidence_retention_days=cfg.evidence_retention_days,
        audit_retention_days=cfg.audit_retention_days,
        evidence_bytes=int(usage["bytes"]),
        evidence_path=str(usage["path"]),
        browser_concurrency=cfg.browser_concurrency,
        full_scan_cron=f"{cfg.full_scan_cron_hour:02d}:{cfg.full_scan_cron_minute:02d}",
    )


@router.post("/retention/run")
def run_retention_now(session: Session = Depends(get_session)) -> dict[str, int]:
    return run_retention(session)


@router.get("", response_model=list[SettingRead])
def list_settings(session: Session = Depends(get_session)) -> list[SettingRead]:
    out: list[SettingRead] = []
    for key in sorted(ALLOWED_KEYS):
        out.append(SettingRead(key=key, value=get_setting(session, key)))
    return out


@router.put("/{key}", response_model=SettingRead)
def update_setting(
    key: str,
    body: SettingUpdate,
    session: Session = Depends(get_session),
) -> SettingRead:
    if key not in ALLOWED_KEYS:
        raise HTTPException(status_code=400, detail=f"Setting key not allowed: {key}")
    set_setting(session, key, body.value)
    log_event(
        session,
        action="settings.updated",
        entity_type="settings",
        entity_id=key,
        detail={"value": body.value},
    )
    session.commit()
    return SettingRead(key=key, value=body.value)
