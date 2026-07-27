"""Job queue helpers — enqueue and list automation work."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlmodel import Session, col, select

from app.models.enums import JobStatus, JobType
from app.models.tables import Job
from app.services.audit import log_event


def enqueue_job(
    session: Session,
    *,
    job_type: JobType,
    profile_id: str | None = None,
    broker_id: str | None = None,
    listing_id: str | None = None,
    priority: int = 50,
    scheduled_for: datetime | None = None,
    payload: dict[str, Any] | None = None,
    max_attempts: int = 3,
) -> Job:
    job = Job(
        type=job_type,
        status=JobStatus.queued,
        profile_id=profile_id,
        broker_id=broker_id,
        listing_id=listing_id,
        priority=priority,
        scheduled_for=scheduled_for or datetime.now(timezone.utc),
        payload_json=payload or {},
        max_attempts=max_attempts,
    )
    session.add(job)
    session.flush()
    log_event(
        session,
        action="job.enqueued",
        actor="system",
        entity_type="job",
        entity_id=job.id,
        detail={"type": job_type.value, "broker_id": broker_id, "profile_id": profile_id},
    )
    return job


def list_jobs(
    session: Session,
    *,
    status: JobStatus | None = None,
    limit: int = 50,
) -> list[Job]:
    stmt = select(Job).order_by(col(Job.created_at).desc()).limit(limit)
    if status is not None:
        stmt = select(Job).where(Job.status == status).order_by(col(Job.created_at).desc()).limit(
            limit
        )
    return list(session.exec(stmt).all())


def claim_next_job(session: Session) -> Job | None:
    """Pick highest priority due job and mark running."""
    now = datetime.now(timezone.utc)
    stmt = (
        select(Job)
        .where(Job.status == JobStatus.queued)
        .where(Job.scheduled_for <= now)
        .order_by(col(Job.priority).desc(), col(Job.scheduled_for).asc())
        .limit(1)
    )
    job = session.exec(stmt).first()
    if not job:
        return None
    job.status = JobStatus.running
    job.started_at = now
    job.attempts += 1
    session.add(job)
    session.commit()
    session.refresh(job)
    return job


def finish_job(
    session: Session,
    job: Job,
    *,
    status: JobStatus,
    error: str | None = None,
    payload_update: dict[str, Any] | None = None,
) -> Job:
    job.status = status
    job.finished_at = datetime.now(timezone.utc)
    job.last_error = error
    if payload_update:
        merged = dict(job.payload_json or {})
        merged.update(payload_update)
        job.payload_json = merged
    session.add(job)
    log_event(
        session,
        action="job.finished",
        actor="system",
        entity_type="job",
        entity_id=job.id,
        detail={"status": status.value, "error": error},
    )
    session.commit()
    session.refresh(job)
    return job


def requeue_or_fail(session: Session, job: Job, error: str) -> Job:
    if job.attempts < job.max_attempts:
        job.status = JobStatus.queued
        job.last_error = error
        job.scheduled_for = datetime.now(timezone.utc)
        # exponential-ish backoff via payload
        backoff = min(3600, 30 * (2 ** max(0, job.attempts - 1)))
        from datetime import timedelta

        job.scheduled_for = datetime.now(timezone.utc) + timedelta(seconds=backoff)
        job.started_at = None
        job.finished_at = None
        session.add(job)
        session.commit()
        session.refresh(job)
        return job
    return finish_job(session, job, status=JobStatus.failed, error=error)
