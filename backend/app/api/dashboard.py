from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlmodel import Session, col, select

from app.config import get_settings
from app.db import get_session
from app.models.enums import BrokerStatus, JobStatus, ListingStatus, TaskStatus
from app.models.tables import Broker, ExposureSnapshot, HumanTask, Job, Listing, Profile
from app.schemas.dashboard import DashboardSummary
from app.schemas.tasks import HumanTaskRead
from app.services.automation import snapshot_exposure
from app.services.scoring import compute_exposure_score
from app.services.settings_store import get_setting

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


class ExposurePoint(BaseModel):
    captured_at: datetime
    score: int
    active_listings: int
    pending: int
    human_required: int


class ExposureHistory(BaseModel):
    profile_id: str
    points: list[ExposurePoint]


@router.get("/summary", response_model=DashboardSummary)
def dashboard_summary(session: Session = Depends(get_session)) -> DashboardSummary:
    cfg = get_settings()
    profiles = list(
        session.exec(select(Profile).where(Profile.archived_at.is_(None))).all()
    )
    listings = list(session.exec(select(Listing)).all())
    open_tasks = list(
        session.exec(select(HumanTask).where(HumanTask.status == TaskStatus.open)).all()
    )
    brokers = list(session.exec(select(Broker)).all())

    score_data = compute_exposure_score(listings, open_tasks)

    primary = next((p for p in profiles if p.is_primary), profiles[0] if profiles else None)

    pending_statuses = {
        ListingStatus.opt_out_submitted,
        ListingStatus.pending_removal,
    }
    pending = sum(1 for li in listings if li.status in pending_statuses)
    active_statuses = {
        ListingStatus.found,
        ListingStatus.opt_out_submitted,
        ListingStatus.pending_removal,
        ListingStatus.relisted,
        ListingStatus.human_required,
        ListingStatus.failed,
    }
    active = sum(1 for li in listings if li.status in active_statuses)

    recent = list(
        session.exec(
            select(HumanTask)
            .where(HumanTask.status == TaskStatus.open)
            .order_by(col(HumanTask.created_at).desc())
            .limit(5)
        ).all()
    )

    onboarding_flag = bool(get_setting(session, "onboarding_complete", False))
    needs_onboarding = len(profiles) == 0 or not onboarding_flag

    jobs_queued = len(
        list(session.exec(select(Job).where(Job.status == JobStatus.queued)).all())
    )
    jobs_running = len(
        list(session.exec(select(Job).where(Job.status == JobStatus.running)).all())
    )

    return DashboardSummary(
        exposure_score=int(score_data["score"]),
        profiles_count=len(profiles),
        active_listings=active,
        pending_opt_outs=pending,
        human_required_open=len(open_tasks),
        brokers_enabled=sum(1 for b in brokers if b.status == BrokerStatus.enabled),
        brokers_total=len(brokers),
        recent_tasks=[HumanTaskRead.model_validate(t) for t in recent],
        formula_version=str(score_data["formula_version"]),
        primary_profile_id=primary.id if primary else None,
        needs_onboarding=needs_onboarding and len(profiles) == 0,
        jobs_queued=jobs_queued,
        jobs_running=jobs_running,
        automation_enabled=cfg.automation_enabled,
        dry_run=cfg.dry_run,
    )


@router.get("/exposure", response_model=ExposureHistory)
def exposure_history(
    profile_id: str | None = None,
    days: int = Query(default=90, ge=1, le=730),
    session: Session = Depends(get_session),
) -> ExposureHistory:
    profiles = list(
        session.exec(select(Profile).where(Profile.archived_at.is_(None))).all()
    )
    if not profiles:
        raise HTTPException(status_code=404, detail="No profiles")
    if profile_id:
        profile = session.get(Profile, profile_id)
        if not profile:
            raise HTTPException(status_code=404, detail="Profile not found")
    else:
        profile = next((p for p in profiles if p.is_primary), profiles[0])

    # Ensure we have a current point so the chart isn't empty after first use
    recent = session.exec(
        select(ExposureSnapshot)
        .where(ExposureSnapshot.profile_id == profile.id)
        .order_by(col(ExposureSnapshot.captured_at).desc())
        .limit(1)
    ).first()
    need_snap = recent is None
    if recent is not None:
        ts = recent.captured_at
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        need_snap = (datetime.now(timezone.utc) - ts).total_seconds() > 3600
    if need_snap:
        snapshot_exposure(session, profile.id)

    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    rows = list(
        session.exec(
            select(ExposureSnapshot)
            .where(ExposureSnapshot.profile_id == profile.id)
            .where(col(ExposureSnapshot.captured_at) >= cutoff)
            .order_by(col(ExposureSnapshot.captured_at).asc())
        ).all()
    )
    return ExposureHistory(
        profile_id=profile.id,
        points=[
            ExposurePoint(
                captured_at=r.captured_at,
                score=r.score,
                active_listings=r.active_listings,
                pending=r.pending,
                human_required=r.human_required,
            )
            for r in rows
        ],
    )
