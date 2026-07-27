"""Persist screenshots / HTML snapshots under /data/evidence."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.config import get_settings


def evidence_root() -> Path:
    settings = get_settings()
    settings.ensure_dirs()
    return settings.evidence_dir


def new_evidence_dir(kind: str, job_id: str | None = None) -> Path:
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    base = evidence_root() / day / kind
    if job_id:
        base = base / job_id[:8]
    base.mkdir(parents=True, exist_ok=True)
    return base


def write_bytes(directory: Path, name: str, data: bytes) -> str:
    path = directory / name
    path.write_bytes(data)
    return str(path)


def write_text(directory: Path, name: str, text: str) -> str:
    path = directory / name
    path.write_text(text, encoding="utf-8")
    return str(path)


def unique_name(prefix: str, ext: str) -> str:
    return f"{prefix}_{uuid4().hex[:10]}.{ext}"
