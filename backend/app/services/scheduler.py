"""APScheduler wiring for job polling and daily full scans."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlmodel import Session, select

from app.config import get_settings
from app.db import get_engine
from app.models.enums import JobStatus, JobType
from app.models.tables import Job, Profile
from app.services.automation import process_job, snapshot_exposure
from app.services.jobs import claim_next_job, enqueue_job
from app.services.retention import run_retention

logger = logging.getLogger("piiwipe.scheduler")

_scheduler: AsyncIOScheduler | None = None
_worker_lock = asyncio.Lock()


async def _tick_process_jobs() -> None:
    if not get_settings().automation_enabled:
        return
    if _worker_lock.locked():
        return
    async with _worker_lock:
        # Process up to N jobs per tick to avoid starvation
        for _ in range(5):
            with Session(get_engine()) as session:
                job = claim_next_job(session)
                if not job:
                    return
                job_id = job.id
            # Re-load in fresh session for processing
            with Session(get_engine()) as session:
                job = session.get(Job, job_id)
                if not job or job.status != JobStatus.running:
                    continue
                try:
                    await process_job(session, job)
                except Exception:  # noqa: BLE001
                    logger.exception("Unhandled job error %s", job_id)


async def _daily_full_scan() -> None:
    if not get_settings().automation_enabled:
        return
    with Session(get_engine()) as session:
        enqueue_job(
            session,
            job_type=JobType.full_scan,
            priority=50,
            payload={"source": "cron", "at": datetime.now(timezone.utc).isoformat()},
        )
        for profile in session.exec(select(Profile).where(Profile.archived_at.is_(None))).all():
            snapshot_exposure(session, profile.id)
        session.commit()
        logger.info("Enqueued daily full scan")


async def _daily_retention() -> None:
    with Session(get_engine()) as session:
        result = run_retention(session)
        logger.info("Retention purge: %s", result)


def start_scheduler() -> AsyncIOScheduler:
    global _scheduler
    if _scheduler is not None:
        return _scheduler

    settings = get_settings()
    # Pin UTC: Playwright base image sets TZ=America/Los_Angeles without zoneinfo,
    # which crashes tzlocal/APScheduler on get_localzone().
    sched = AsyncIOScheduler(timezone=timezone.utc)
    sched.add_job(
        _tick_process_jobs,
        "interval",
        seconds=max(5, settings.job_poll_seconds),
        id="process_jobs",
        replace_existing=True,
        max_instances=1,
        timezone=timezone.utc,
    )
    sched.add_job(
        _daily_full_scan,
        "cron",
        hour=settings.full_scan_cron_hour,
        minute=settings.full_scan_cron_minute,
        id="daily_full_scan",
        replace_existing=True,
        timezone=timezone.utc,
    )
    sched.add_job(
        _daily_retention,
        "cron",
        hour=4,
        minute=30,
        id="daily_retention",
        replace_existing=True,
        timezone=timezone.utc,
    )
    sched.start()
    _scheduler = sched
    logger.info(
        "Scheduler started (UTC; poll=%ss, daily scan=%02d:%02d UTC)",
        settings.job_poll_seconds,
        settings.full_scan_cron_hour,
        settings.full_scan_cron_minute,
    )
    return sched


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
        logger.info("Scheduler stopped")
