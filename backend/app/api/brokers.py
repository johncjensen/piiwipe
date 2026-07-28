from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlmodel import Session

from app.config import get_settings
from app.db import get_session
from app.engine.playbook_loader import PlaybookLoader
from app.models.enums import BrokerStatus
from app.models.tables import Broker
from app.services.brokers_sync import list_broker_rows, sync_brokers_from_playbooks

router = APIRouter(prefix="/brokers", tags=["brokers"])


class BrokerRead(BaseModel):
    id: str
    name: str
    category: str
    priority: int
    playbook_version: str
    status: BrokerStatus
    legal_basis: str
    expected_processing_days: int
    has_captcha: bool
    website_url: str | None
    opt_out_url: str | None
    countries: list[str] = []
    notes: str | None

    model_config = {"from_attributes": True}

    @classmethod
    def from_broker(cls, broker: Broker) -> "BrokerRead":
        return cls(
            id=broker.id,
            name=broker.name,
            category=broker.category,
            priority=broker.priority,
            playbook_version=broker.playbook_version,
            status=broker.status,
            legal_basis=broker.legal_basis,
            expected_processing_days=broker.expected_processing_days,
            has_captcha=broker.has_captcha,
            website_url=broker.website_url,
            opt_out_url=broker.opt_out_url,
            countries=list(broker.countries_json or []),
            notes=broker.notes,
        )


class SyncResult(BaseModel):
    synced: int


@router.get("", response_model=list[BrokerRead])
def list_brokers(session: Session = Depends(get_session)) -> list[BrokerRead]:
    return [BrokerRead.from_broker(b) for b in list_broker_rows(session)]


@router.post("/sync", response_model=SyncResult)
def sync_brokers(session: Session = Depends(get_session)) -> SyncResult:
    settings = get_settings()
    loader = PlaybookLoader(settings.playbooks_dir)
    count = sync_brokers_from_playbooks(session, loader)
    return SyncResult(synced=count)
