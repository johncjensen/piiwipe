"""Simple key/value settings in SQLite (non-secret config only)."""

from datetime import datetime, timezone
from typing import Any

from sqlmodel import Session

from app.models.tables import Setting


def get_setting(session: Session, key: str, default: Any = None) -> Any:
    row = session.get(Setting, key)
    if row is None:
        return default
    return row.value_json.get("value", default)


def set_setting(session: Session, key: str, value: Any) -> Setting:
    row = session.get(Setting, key)
    if row is None:
        row = Setting(key=key, value_json={"value": value}, updated_at=datetime.now(timezone.utc))
    else:
        row.value_json = {"value": value}
        row.updated_at = datetime.now(timezone.utc)
    session.add(row)
    return row
