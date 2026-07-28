"""Sync YAML playbooks into the brokers table."""

from datetime import datetime, timezone

from sqlmodel import Session, select

from app.engine.playbook_loader import PlaybookLoader
from app.models.enums import BrokerStatus
from app.models.tables import Broker


def sync_brokers_from_playbooks(session: Session, loader: PlaybookLoader) -> int:
    playbooks = loader.load_all(validate=True)
    now = datetime.now(timezone.utc)
    count = 0

    for pb in playbooks:
        existing = session.get(Broker, pb.id)
        status = BrokerStatus.enabled if pb.enabled else BrokerStatus.disabled
        countries = list(pb.countries or [])
        if existing is None:
            session.add(
                Broker(
                    id=pb.id,
                    name=pb.name,
                    category=pb.category,
                    priority=pb.priority,
                    playbook_version=pb.version,
                    status=status,
                    legal_basis=pb.legal_basis,
                    expected_processing_days=pb.expected_processing_days,
                    has_captcha=pb.has_captcha,
                    website_url=pb.website_url,
                    opt_out_url=pb.opt_out_url,
                    countries_json=countries,
                    notes=pb.notes or None,
                    created_at=now,
                    updated_at=now,
                )
            )
        else:
            existing.name = pb.name
            existing.category = pb.category
            existing.priority = pb.priority
            existing.playbook_version = pb.version
            existing.status = status
            existing.legal_basis = pb.legal_basis
            existing.expected_processing_days = pb.expected_processing_days
            existing.has_captcha = pb.has_captcha
            existing.website_url = pb.website_url
            existing.opt_out_url = pb.opt_out_url
            existing.countries_json = countries
            existing.notes = pb.notes or None
            existing.updated_at = now
            session.add(existing)
        count += 1

    session.commit()
    return count


def list_broker_rows(session: Session) -> list[Broker]:
    return list(session.exec(select(Broker).order_by(Broker.priority.desc(), Broker.name)).all())
