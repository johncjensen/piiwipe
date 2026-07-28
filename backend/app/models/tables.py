from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from sqlalchemy import JSON, Column, Text
from sqlmodel import Field, SQLModel

from app.models.enums import (
    BrokerStatus,
    IdentifierKind,
    JobStatus,
    JobType,
    ListingStatus,
    OptOutMethod,
    TaskPriority,
    TaskStatus,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _uuid() -> str:
    return str(uuid4())


class Profile(SQLModel, table=True):
    __tablename__ = "profiles"

    id: str = Field(default_factory=_uuid, primary_key=True)
    display_name: str = Field(index=True)
    is_primary: bool = Field(default=False)
    notes: str | None = Field(default=None, sa_column=Column(Text))
    created_at: datetime = Field(default_factory=_utcnow)
    updated_at: datetime = Field(default_factory=_utcnow)
    archived_at: datetime | None = Field(default=None)


class ProfileIdentifier(SQLModel, table=True):
    __tablename__ = "profile_identifiers"

    id: str = Field(default_factory=_uuid, primary_key=True)
    profile_id: str = Field(foreign_key="profiles.id", index=True)
    kind: IdentifierKind = Field(index=True)
    # Structured value: freeform string fields live under {"value": "..."} or address parts
    value_json: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    is_current: bool = Field(default=True)
    notes: str | None = Field(default=None)
    created_at: datetime = Field(default_factory=_utcnow)


class Broker(SQLModel, table=True):
    __tablename__ = "brokers"

    id: str = Field(primary_key=True)  # slug, e.g. "spokeo"
    name: str
    category: str = Field(default="people_search")
    priority: int = Field(default=50)
    playbook_version: str = Field(default="0.0.0")
    status: BrokerStatus = Field(default=BrokerStatus.disabled)
    legal_basis: str = Field(default="generic")
    expected_processing_days: int = Field(default=30)
    has_captcha: bool = Field(default=False)
    website_url: str | None = Field(default=None)
    opt_out_url: str | None = Field(default=None)
    # ISO country markets this broker covers, e.g. ["US"], ["CA"], ["US","CA"].
    # Empty list = all markets (utility / manual brokers).
    countries_json: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    notes: str | None = Field(default=None, sa_column=Column(Text))
    last_health_ok_at: datetime | None = Field(default=None)
    last_health_error: str | None = Field(default=None)
    created_at: datetime = Field(default_factory=_utcnow)
    updated_at: datetime = Field(default_factory=_utcnow)


class Listing(SQLModel, table=True):
    __tablename__ = "listings"

    id: str = Field(default_factory=_uuid, primary_key=True)
    profile_id: str = Field(foreign_key="profiles.id", index=True)
    broker_id: str = Field(foreign_key="brokers.id", index=True)
    external_url: str | None = Field(default=None)
    external_id: str | None = Field(default=None, index=True)
    match_confidence: float = Field(default=0.0)
    matched_fields_json: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    status: ListingStatus = Field(default=ListingStatus.found, index=True)
    first_seen_at: datetime = Field(default_factory=_utcnow)
    last_seen_at: datetime = Field(default_factory=_utcnow)
    removed_at: datetime | None = Field(default=None)
    next_recheck_at: datetime | None = Field(default=None, index=True)
    raw_snapshot_path: str | None = Field(default=None)
    notes: str | None = Field(default=None)


class OptOutAttempt(SQLModel, table=True):
    __tablename__ = "opt_out_attempts"

    id: str = Field(default_factory=_uuid, primary_key=True)
    listing_id: str = Field(foreign_key="listings.id", index=True)
    method: OptOutMethod = Field(default=OptOutMethod.form)
    status: str = Field(default="pending")
    started_at: datetime = Field(default_factory=_utcnow)
    completed_at: datetime | None = Field(default=None)
    confirmation_ref: str | None = Field(default=None)
    evidence_paths_json: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    error_message: str | None = Field(default=None, sa_column=Column(Text))
    playbook_step_failed: str | None = Field(default=None)
    solver_used: bool = Field(default=False)


class Job(SQLModel, table=True):
    __tablename__ = "jobs"

    id: str = Field(default_factory=_uuid, primary_key=True)
    type: JobType
    status: JobStatus = Field(default=JobStatus.queued, index=True)
    profile_id: str | None = Field(default=None, foreign_key="profiles.id", index=True)
    broker_id: str | None = Field(default=None, foreign_key="brokers.id", index=True)
    listing_id: str | None = Field(default=None, foreign_key="listings.id", index=True)
    priority: int = Field(default=50)
    scheduled_for: datetime = Field(default_factory=_utcnow, index=True)
    started_at: datetime | None = Field(default=None)
    finished_at: datetime | None = Field(default=None)
    attempts: int = Field(default=0)
    max_attempts: int = Field(default=3)
    last_error: str | None = Field(default=None, sa_column=Column(Text))
    payload_json: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=_utcnow)


class HumanTask(SQLModel, table=True):
    __tablename__ = "human_tasks"

    id: str = Field(default_factory=_uuid, primary_key=True)
    listing_id: str | None = Field(default=None, foreign_key="listings.id", index=True)
    job_id: str | None = Field(default=None, foreign_key="jobs.id", index=True)
    title: str
    instructions_md: str = Field(default="", sa_column=Column(Text))
    status: TaskStatus = Field(default=TaskStatus.open, index=True)
    priority: TaskPriority = Field(default=TaskPriority.normal)
    evidence_paths_json: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    deep_link_url: str | None = Field(default=None)
    resolution_notes: str | None = Field(default=None, sa_column=Column(Text))
    created_at: datetime = Field(default_factory=_utcnow)
    resolved_at: datetime | None = Field(default=None)


class AuditEvent(SQLModel, table=True):
    __tablename__ = "audit_events"

    id: str = Field(default_factory=_uuid, primary_key=True)
    ts: datetime = Field(default_factory=_utcnow, index=True)
    actor: str = Field(default="system")  # system | user
    action: str = Field(index=True)
    entity_type: str | None = Field(default=None)
    entity_id: str | None = Field(default=None, index=True)
    detail_json: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))


class ExposureSnapshot(SQLModel, table=True):
    __tablename__ = "exposure_snapshots"

    id: str = Field(default_factory=_uuid, primary_key=True)
    profile_id: str = Field(foreign_key="profiles.id", index=True)
    captured_at: datetime = Field(default_factory=_utcnow, index=True)
    active_listings: int = Field(default=0)
    pending: int = Field(default=0)
    human_required: int = Field(default=0)
    removed_30d: int = Field(default=0)
    score: int = Field(default=100)
    formula_version: str = Field(default="v1")


class Setting(SQLModel, table=True):
    __tablename__ = "settings"

    key: str = Field(primary_key=True)
    value_json: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    updated_at: datetime = Field(default_factory=_utcnow)
