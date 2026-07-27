from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app.db import get_session
from app.models.enums import ListingStatus, OptOutMethod, TaskPriority
from app.models.tables import Broker, HumanTask, Listing, OptOutAttempt, Profile
from app.services.audit import log_event

router = APIRouter(prefix="/listings", tags=["listings"])

# Allowed one-click actions for the dashboard / listings UI
QUICK_ACTIONS = {
    "mark_submitted": ListingStatus.opt_out_submitted,
    "mark_pending": ListingStatus.pending_removal,
    "mark_removed": ListingStatus.removed,
    "mark_relisted": ListingStatus.relisted,
    "mark_ignored": ListingStatus.ignored,
    "needs_human": ListingStatus.human_required,
    "mark_failed": ListingStatus.failed,
    "reopen": ListingStatus.found,
}


class ListingCreate(BaseModel):
    profile_id: str
    broker_id: str
    external_url: str | None = None
    external_id: str | None = None
    match_confidence: float = Field(default=0.9, ge=0.0, le=1.0)
    matched_fields_json: dict[str, Any] = Field(default_factory=dict)
    status: ListingStatus = ListingStatus.found
    notes: str | None = None
    create_human_task: bool = False


class ListingRead(BaseModel):
    id: str
    profile_id: str
    broker_id: str
    external_url: str | None
    external_id: str | None
    match_confidence: float
    matched_fields_json: dict[str, Any]
    status: ListingStatus
    first_seen_at: datetime
    last_seen_at: datetime
    removed_at: datetime | None
    next_recheck_at: datetime | None
    notes: str | None

    model_config = {"from_attributes": True}


class ListingStatusUpdate(BaseModel):
    status: ListingStatus
    notes: str | None = None
    schedule_recheck_days: int | None = Field(
        default=None,
        description="If set, schedule next_recheck_at this many days from now",
    )


class QuickActionRequest(BaseModel):
    action: str = Field(
        description="mark_submitted | mark_pending | mark_removed | mark_relisted | "
        "mark_ignored | needs_human | mark_failed | reopen"
    )
    notes: str | None = None
    create_human_task: bool = False


class CreateTaskForListing(BaseModel):
    title: str | None = None
    instructions_md: str | None = None
    priority: TaskPriority = TaskPriority.normal


def _apply_status(
    listing: Listing,
    new_status: ListingStatus,
    *,
    notes: str | None = None,
    schedule_recheck_days: int | None = None,
    broker: Broker | None = None,
) -> None:
    listing.status = new_status
    listing.last_seen_at = datetime.now(timezone.utc)
    if notes is not None:
        listing.notes = notes
    if new_status == ListingStatus.removed:
        listing.removed_at = datetime.now(timezone.utc)
        days = schedule_recheck_days
        if days is None and broker:
            days = max(broker.expected_processing_days, 30)
        if days is None:
            days = 30
        listing.next_recheck_at = datetime.now(timezone.utc) + timedelta(days=days)
    elif new_status in (
        ListingStatus.opt_out_submitted,
        ListingStatus.pending_removal,
    ):
        days = schedule_recheck_days
        if days is None and broker:
            days = broker.expected_processing_days
        if days is None:
            days = 14
        listing.next_recheck_at = datetime.now(timezone.utc) + timedelta(days=days)
    elif new_status == ListingStatus.relisted:
        listing.removed_at = None
        listing.next_recheck_at = None
    elif schedule_recheck_days is not None:
        listing.next_recheck_at = datetime.now(timezone.utc) + timedelta(days=schedule_recheck_days)


@router.get("", response_model=list[ListingRead])
def list_listings(
    profile_id: str | None = None,
    status_filter: ListingStatus | None = None,
    session: Session = Depends(get_session),
) -> list[Listing]:
    stmt = select(Listing).order_by(Listing.last_seen_at.desc())
    if profile_id:
        stmt = stmt.where(Listing.profile_id == profile_id)
    if status_filter:
        stmt = stmt.where(Listing.status == status_filter)
    return list(session.exec(stmt).all())


@router.get("/{listing_id}", response_model=ListingRead)
def get_listing(listing_id: str, session: Session = Depends(get_session)) -> Listing:
    listing = session.get(Listing, listing_id)
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")
    return listing


@router.post("", response_model=ListingRead, status_code=status.HTTP_201_CREATED)
def create_listing(
    body: ListingCreate,
    session: Session = Depends(get_session),
) -> Listing:
    if not session.get(Profile, body.profile_id):
        raise HTTPException(status_code=404, detail="Profile not found")
    if not session.get(Broker, body.broker_id):
        raise HTTPException(
            status_code=404,
            detail="Broker not found — run POST /api/brokers/sync first",
        )

    listing = Listing(
        profile_id=body.profile_id,
        broker_id=body.broker_id,
        external_url=body.external_url,
        external_id=body.external_id,
        match_confidence=body.match_confidence,
        matched_fields_json=body.matched_fields_json,
        status=body.status,
        notes=body.notes,
    )
    session.add(listing)
    session.flush()

    if body.create_human_task:
        session.add(
            HumanTask(
                listing_id=listing.id,
                title=f"Review listing on {body.broker_id}",
                instructions_md=(
                    f"A listing was recorded for broker `{body.broker_id}`.\n\n"
                    f"URL: {body.external_url or '_none_'}\n\n"
                    "Confirm it is you and complete opt-out if automation is not available yet."
                ),
                deep_link_url=body.external_url,
            )
        )

    log_event(
        session,
        action="listing.created",
        entity_type="listing",
        entity_id=listing.id,
        detail={"broker_id": body.broker_id, "profile_id": body.profile_id},
    )
    session.commit()
    session.refresh(listing)
    return listing


@router.patch("/{listing_id}", response_model=ListingRead)
def update_listing_status(
    listing_id: str,
    body: ListingStatusUpdate,
    session: Session = Depends(get_session),
) -> Listing:
    listing = session.get(Listing, listing_id)
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")

    broker = session.get(Broker, listing.broker_id)
    _apply_status(
        listing,
        body.status,
        notes=body.notes,
        schedule_recheck_days=body.schedule_recheck_days,
        broker=broker,
    )
    session.add(listing)
    log_event(
        session,
        action="listing.status_updated",
        entity_type="listing",
        entity_id=listing.id,
        detail={"status": body.status.value},
    )
    session.commit()
    session.refresh(listing)
    return listing


@router.post("/{listing_id}/actions", response_model=ListingRead)
def listing_quick_action(
    listing_id: str,
    body: QuickActionRequest,
    session: Session = Depends(get_session),
) -> Listing:
    listing = session.get(Listing, listing_id)
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")
    if body.action not in QUICK_ACTIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown action. Choose one of: {', '.join(sorted(QUICK_ACTIONS))}",
        )

    new_status = QUICK_ACTIONS[body.action]
    broker = session.get(Broker, listing.broker_id)
    _apply_status(listing, new_status, notes=body.notes, broker=broker)
    session.add(listing)

    if body.action in ("mark_submitted", "mark_pending"):
        session.add(
            OptOutAttempt(
                listing_id=listing.id,
                method=OptOutMethod.human,
                status="submitted" if body.action == "mark_submitted" else "pending",
                completed_at=datetime.now(timezone.utc)
                if body.action == "mark_submitted"
                else None,
            )
        )

    if body.create_human_task or body.action == "needs_human":
        session.add(
            HumanTask(
                listing_id=listing.id,
                title=f"Human required: {listing.broker_id}",
                instructions_md=(
                    body.notes
                    or f"Listing `{listing.id}` on `{listing.broker_id}` needs attention.\n\n"
                    f"URL: {listing.external_url or '_none_'}"
                ),
                deep_link_url=listing.external_url,
                priority=TaskPriority.high
                if body.action == "needs_human"
                else TaskPriority.normal,
            )
        )

    log_event(
        session,
        action="listing.quick_action",
        entity_type="listing",
        entity_id=listing.id,
        detail={"action": body.action, "status": new_status.value},
    )
    session.commit()
    session.refresh(listing)
    return listing


@router.post("/{listing_id}/tasks", status_code=status.HTTP_201_CREATED)
def create_task_for_listing(
    listing_id: str,
    body: CreateTaskForListing,
    session: Session = Depends(get_session),
) -> dict:
    listing = session.get(Listing, listing_id)
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")

    task = HumanTask(
        listing_id=listing.id,
        title=body.title or f"Work listing on {listing.broker_id}",
        instructions_md=body.instructions_md
        or (
            f"Complete opt-out for listing on `{listing.broker_id}`.\n\n"
            f"URL: {listing.external_url or '_none_'}"
        ),
        deep_link_url=listing.external_url,
        priority=body.priority,
    )
    session.add(task)
    if listing.status not in (ListingStatus.removed, ListingStatus.ignored):
        listing.status = ListingStatus.human_required
        session.add(listing)
    log_event(
        session,
        action="listing.task_created",
        entity_type="listing",
        entity_id=listing.id,
    )
    session.commit()
    session.refresh(task)
    return {
        "id": task.id,
        "title": task.title,
        "status": task.status.value,
        "listing_id": listing.id,
    }
