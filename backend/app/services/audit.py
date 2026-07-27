from typing import Any

from sqlmodel import Session

from app.models.tables import AuditEvent


def log_event(
    session: Session,
    *,
    action: str,
    actor: str = "user",
    entity_type: str | None = None,
    entity_id: str | None = None,
    detail: dict[str, Any] | None = None,
) -> AuditEvent:
    event = AuditEvent(
        actor=actor,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        detail_json=detail or {},
    )
    session.add(event)
    return event
