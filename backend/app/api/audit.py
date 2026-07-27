from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlmodel import Session, col, select

from app.db import get_session
from app.models.tables import AuditEvent

router = APIRouter(prefix="/audit", tags=["audit"])


class AuditEventRead(BaseModel):
    id: str
    ts: datetime
    actor: str
    action: str
    entity_type: str | None
    entity_id: str | None
    detail_json: dict[str, Any]

    model_config = {"from_attributes": True}


@router.get("", response_model=list[AuditEventRead])
def list_audit_events(
    limit: int = Query(default=100, ge=1, le=500),
    action: str | None = None,
    entity_type: str | None = None,
    session: Session = Depends(get_session),
) -> list[AuditEvent]:
    stmt = select(AuditEvent).order_by(col(AuditEvent.ts).desc()).limit(limit)
    if action:
        stmt = stmt.where(AuditEvent.action == action)
    if entity_type:
        stmt = stmt.where(AuditEvent.entity_type == entity_type)
    return list(session.exec(stmt).all())
