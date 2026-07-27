from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app.db import get_session
from app.models.enums import JobStatus, JobType
from app.models.tables import Broker, Job, Listing, Profile
from app.services.automation import enqueue_full_scan, enqueue_opt_out
from app.services.jobs import enqueue_job, list_jobs

router = APIRouter(prefix="/jobs", tags=["jobs"])


class JobRead(BaseModel):
    id: str
    type: JobType
    status: JobStatus
    profile_id: str | None
    broker_id: str | None
    listing_id: str | None
    priority: int
    scheduled_for: datetime
    started_at: datetime | None
    finished_at: datetime | None
    attempts: int
    max_attempts: int
    last_error: str | None
    payload_json: dict[str, Any]
    created_at: datetime

    model_config = {"from_attributes": True}


class EnqueueScanRequest(BaseModel):
    profile_id: str | None = None


class EnqueueSearchRequest(BaseModel):
    profile_id: str
    broker_id: str


class EnqueueOptOutRequest(BaseModel):
    listing_id: str


class EnqueueHealthRequest(BaseModel):
    broker_id: str | None = Field(
        default=None, description="If omitted, enqueue health for all enabled brokers"
    )


@router.get("", response_model=list[JobRead])
def get_jobs(
    status_filter: JobStatus | None = None,
    limit: int = 50,
    session: Session = Depends(get_session),
) -> list[Job]:
    return list_jobs(session, status=status_filter, limit=limit)


@router.get("/{job_id}", response_model=JobRead)
def get_job(job_id: str, session: Session = Depends(get_session)) -> Job:
    job = session.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.post("/scan", response_model=JobRead, status_code=status.HTTP_201_CREATED)
def trigger_full_scan(
    body: EnqueueScanRequest | None = None,
    session: Session = Depends(get_session),
) -> Job:
    body = body or EnqueueScanRequest()
    if body.profile_id and not session.get(Profile, body.profile_id):
        raise HTTPException(status_code=404, detail="Profile not found")
    job = enqueue_full_scan(session, profile_id=body.profile_id)
    session.commit()
    session.refresh(job)
    return job


@router.post("/search", response_model=JobRead, status_code=status.HTTP_201_CREATED)
def trigger_search(
    body: EnqueueSearchRequest,
    session: Session = Depends(get_session),
) -> Job:
    if not session.get(Profile, body.profile_id):
        raise HTTPException(status_code=404, detail="Profile not found")
    if not session.get(Broker, body.broker_id):
        raise HTTPException(status_code=404, detail="Broker not found")
    job = enqueue_job(
        session,
        job_type=JobType.targeted_search,
        profile_id=body.profile_id,
        broker_id=body.broker_id,
        priority=65,
    )
    session.commit()
    session.refresh(job)
    return job


@router.post("/opt-out", response_model=JobRead, status_code=status.HTTP_201_CREATED)
def trigger_opt_out(
    body: EnqueueOptOutRequest,
    session: Session = Depends(get_session),
) -> Job:
    if not session.get(Listing, body.listing_id):
        raise HTTPException(status_code=404, detail="Listing not found")
    try:
        job = enqueue_opt_out(session, body.listing_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    session.commit()
    session.refresh(job)
    return job


@router.post("/health", response_model=list[JobRead], status_code=status.HTTP_201_CREATED)
def trigger_health(
    body: EnqueueHealthRequest | None = None,
    session: Session = Depends(get_session),
) -> list[Job]:
    body = body or EnqueueHealthRequest()
    jobs: list[Job] = []
    if body.broker_id:
        if not session.get(Broker, body.broker_id):
            raise HTTPException(status_code=404, detail="Broker not found")
        jobs.append(
            enqueue_job(
                session,
                job_type=JobType.health_check,
                broker_id=body.broker_id,
                priority=30,
            )
        )
    else:
        brokers = session.exec(select(Broker)).all()
        for b in brokers:
            jobs.append(
                enqueue_job(
                    session,
                    job_type=JobType.health_check,
                    broker_id=b.id,
                    priority=30,
                )
            )
    session.commit()
    for j in jobs:
        session.refresh(j)
    return jobs


@router.post("/{job_id}/cancel", response_model=JobRead)
def cancel_job(job_id: str, session: Session = Depends(get_session)) -> Job:
    job = session.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.status not in (JobStatus.queued, JobStatus.running):
        raise HTTPException(status_code=400, detail=f"Cannot cancel job in status {job.status}")
    job.status = JobStatus.cancelled
    session.add(job)
    session.commit()
    session.refresh(job)
    return job
