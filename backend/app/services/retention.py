"""Purge old evidence files and audit rows per retention settings."""

from __future__ import annotations

import logging
import shutil
from datetime import datetime, timedelta, timezone

from sqlmodel import Session, col, select

from app.config import get_settings
from app.models.tables import AuditEvent
from app.services.audit import log_event

logger = logging.getLogger("piiwipe.retention")


def purge_evidence(days: int | None = None) -> int:
    settings = get_settings()
    retain = settings.evidence_retention_days if days is None else days
    if retain <= 0:
        return 0
    root = settings.evidence_dir
    if not root.exists():
        return 0
    cutoff = datetime.now(timezone.utc) - timedelta(days=retain)
    removed = 0
    for day_dir in root.iterdir():
        if not day_dir.is_dir():
            continue
        try:
            day = datetime.strptime(day_dir.name, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        except ValueError:
            continue
        if day < cutoff:
            shutil.rmtree(day_dir, ignore_errors=True)
            removed += 1
            logger.info("Purged evidence dir %s", day_dir)
    return removed


def purge_audit(session: Session, days: int | None = None) -> int:
    settings = get_settings()
    retain = settings.audit_retention_days if days is None else days
    if retain <= 0:
        return 0
    cutoff = datetime.now(timezone.utc) - timedelta(days=retain)
    rows = list(
        session.exec(select(AuditEvent).where(col(AuditEvent.ts) < cutoff)).all()
    )
    for row in rows:
        session.delete(row)
    return len(rows)


def run_retention(session: Session) -> dict[str, int]:
    evid = purge_evidence()
    audit = purge_audit(session)
    if evid or audit:
        log_event(
            session,
            action="retention.purged",
            actor="system",
            entity_type="system",
            detail={"evidence_dirs": evid, "audit_rows": audit},
        )
    session.commit()
    return {"evidence_dirs": evid, "audit_rows": audit}


def evidence_disk_usage() -> dict[str, int | str]:
    root = get_settings().evidence_dir
    if not root.exists():
        return {"bytes": 0, "path": str(root)}
    total = 0
    for path in root.rglob("*"):
        if path.is_file():
            total += path.stat().st_size
    return {"bytes": total, "path": str(root)}
