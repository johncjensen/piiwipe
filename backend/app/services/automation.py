"""Orchestrate scans, opt-outs, health checks, and rechecks."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlmodel import Session, select

from app.config import get_settings
from app.engine.browser import browser_page, try_stealth
from app.engine.playbook_loader import Playbook, PlaybookLoader
from app.engine.profile_context import load_profile_context
from app.engine.step_runner import RunResult, run_steps
from app.models.enums import (
    BrokerStatus,
    JobStatus,
    JobType,
    ListingStatus,
    OptOutMethod,
    TaskPriority,
    TaskStatus,
)
from app.models.tables import Broker, HumanTask, Job, Listing, OptOutAttempt, Profile
from app.services.audit import log_event
from app.services.jobs import enqueue_job, finish_job, requeue_or_fail
from app.services.markets import broker_matches_profile, profile_market_countries
from app.services.notifications import NotifyKind, notify
from app.services.scoring import compute_exposure_score

logger = logging.getLogger("piiwipe.automation")


def _loader() -> PlaybookLoader:
    return PlaybookLoader(get_settings().playbooks_dir)


async def _run_playbook_section(
    session: Session,
    *,
    playbook: Playbook,
    section: str,
    profile_id: str,
    job_id: str | None,
    extra_ctx: dict[str, Any] | None = None,
) -> RunResult:
    steps = (playbook.search if section == "search" else playbook.opt_out).get("steps") or []
    if not steps:
        return RunResult(ok=True, error=None)

    ctx = load_profile_context(session, profile_id)
    if extra_ctx:
        ctx.update(extra_ctx)
    async with browser_page() as (_ctx, page):
        if page is not None:
            await try_stealth(page)
        return await run_steps(steps, page=page, ctx=ctx, job_id=job_id)


def _create_human_task(
    session: Session,
    *,
    title: str,
    instructions: str,
    listing_id: str | None = None,
    job_id: str | None = None,
    deep_link: str | None = None,
    priority: TaskPriority = TaskPriority.high,
    evidence: list[str] | None = None,
) -> HumanTask:
    task = HumanTask(
        title=title,
        instructions_md=instructions,
        listing_id=listing_id,
        job_id=job_id,
        deep_link_url=deep_link,
        priority=priority,
        evidence_paths_json=evidence or [],
        status=TaskStatus.open,
    )
    session.add(task)
    return task


async def process_job(session: Session, job: Job) -> Job:
    settings = get_settings()
    if not settings.automation_enabled and job.type != JobType.health_check:
        return finish_job(
            session,
            job,
            status=JobStatus.cancelled,
            error="Automation disabled",
        )

    try:
        if job.type == JobType.health_check:
            return await _job_health_check(session, job)
        if job.type == JobType.full_scan:
            return await _job_full_scan(session, job)
        if job.type == JobType.targeted_search:
            return await _job_targeted_search(session, job)
        if job.type == JobType.opt_out:
            return await _job_opt_out(session, job)
        if job.type == JobType.recheck:
            return await _job_recheck(session, job)
        return finish_job(session, job, status=JobStatus.failed, error=f"Unknown type {job.type}")
    except Exception as exc:  # noqa: BLE001
        logger.exception("Job %s failed", job.id)
        return requeue_or_fail(session, job, str(exc))


async def _job_health_check(session: Session, job: Job) -> Job:
    broker_id = job.broker_id
    if not broker_id:
        return finish_job(session, job, status=JobStatus.failed, error="broker_id required")

    loader = _loader()
    playbooks = {p.id: p for p in loader.load_all()}
    pb = playbooks.get(broker_id)
    broker = session.get(Broker, broker_id)
    if not pb or not broker:
        return finish_job(session, job, status=JobStatus.failed, error="broker/playbook missing")

    steps = (pb.search or {}).get("steps") or []
    if not steps and pb.website_url:
        steps = [
            {"name": "open_home", "action": "goto", "url": pb.website_url},
            {"name": "shot", "action": "screenshot"},
        ]
    if not steps:
        broker.last_health_ok_at = datetime.now(timezone.utc)
        broker.last_health_error = None
        session.add(broker)
        return finish_job(
            session,
            job,
            status=JobStatus.succeeded,
            payload_update={"note": "no steps; marked ok"},
        )

    profile_id = job.profile_id
    if not profile_id:
        primary = session.exec(
            select(Profile).where(Profile.is_primary == True)  # noqa: E712
        ).first()
        if not primary:
            primary = session.exec(select(Profile)).first()
        profile_id = primary.id if primary else None

    if profile_id:
        result = await _run_playbook_section(
            session,
            playbook=pb,
            section="search",
            profile_id=profile_id,
            job_id=job.id,
        )
    else:
        async with browser_page() as (_c, page):
            result = await run_steps(
                steps,
                page=page,
                ctx={"full_name": "Health Check", "email": "", "phone": ""},
                job_id=job.id,
            )

    if result.ok:
        broker.last_health_ok_at = datetime.now(timezone.utc)
        broker.last_health_error = None
        if broker.status == BrokerStatus.broken:
            broker.status = BrokerStatus.enabled if pb.enabled else BrokerStatus.disabled
    else:
        broker.last_health_error = result.error or result.failed_step or "health failed"
        if not result.needs_human:
            broker.status = BrokerStatus.broken
    session.add(broker)
    session.commit()

    if result.ok:
        status = JobStatus.succeeded
    elif result.needs_human:
        status = JobStatus.needs_human
    else:
        status = JobStatus.failed
    return finish_job(
        session,
        job,
        status=status,
        error=result.error,
        payload_update={
            "evidence": result.evidence_paths,
            "failed_step": result.failed_step,
            "steps": [{"name": s.name, "ok": s.ok, "msg": s.message} for s in result.steps],
        },
    )


async def _job_targeted_search(session: Session, job: Job) -> Job:
    if not job.profile_id or not job.broker_id:
        return finish_job(
            session, job, status=JobStatus.failed, error="profile_id and broker_id required"
        )

    loader = _loader()
    playbooks = {p.id: p for p in loader.load_all()}
    pb = playbooks.get(job.broker_id)
    if not pb:
        return finish_job(session, job, status=JobStatus.failed, error="playbook missing")

    method = (pb.search or {}).get("method", "manual")
    if method == "manual" or not (pb.search or {}).get("steps"):
        _create_human_task(
            session,
            title=f"Manual search: {pb.name}",
            instructions=(
                f"Playbook `{pb.id}` has no automated search.\n\n"
                f"Search for the profile and add listings manually.\n"
                f"Website: {pb.website_url or 'n/a'}"
            ),
            job_id=job.id,
            deep_link=pb.website_url,
            priority=TaskPriority.normal,
        )
        session.commit()
        await notify(
            NotifyKind.human_required,
            f"Manual search needed: {pb.name}",
            f"Profile {job.profile_id} — no automated search steps.",
        )
        return finish_job(
            session,
            job,
            status=JobStatus.needs_human,
            payload_update={"reason": "manual_search"},
        )

    result = await _run_playbook_section(
        session, playbook=pb, section="search", profile_id=job.profile_id, job_id=job.id
    )

    created_listings = _ingest_matches(
        session,
        profile_id=job.profile_id,
        broker_id=job.broker_id,
        result=result,
        job_id=job.id,
    )

    if result.needs_human:
        _create_human_task(
            session,
            title=f"Search needs human: {pb.name}",
            instructions=(
                f"Automation could not finish search on `{pb.id}`.\n\n"
                f"Failed step: {result.failed_step}\n"
                f"Error: {result.error or '; '.join(result.human_messages)}"
            ),
            job_id=job.id,
            deep_link=pb.website_url,
            evidence=result.evidence_paths,
        )
        session.commit()
        await notify(
            NotifyKind.human_required,
            f"Search needs help: {pb.name}",
            result.error or result.failed_step or "see task queue",
        )
        return finish_job(
            session,
            job,
            status=JobStatus.needs_human,
            error=result.error,
            payload_update={
                "listings_created": created_listings,
                "evidence": result.evidence_paths,
            },
        )

    if not result.ok:
        return requeue_or_fail(session, job, result.error or "search failed")

    if created_listings:
        await notify(
            NotifyKind.finding,
            f"New listings on {pb.name}",
            f"Created {len(created_listings)} listing(s) for profile {job.profile_id}",
        )

    return finish_job(
        session,
        job,
        status=JobStatus.succeeded,
        payload_update={
            "listings_created": created_listings,
            "evidence": result.evidence_paths,
            "extracted": result.extracted,
        },
    )


def _ingest_matches(
    session: Session,
    *,
    profile_id: str,
    broker_id: str,
    result: RunResult,
    job_id: str | None,
) -> list[str]:
    matches = result.extracted.get("matches") or result.extracted.get("dry_run_matches") or []
    created: list[str] = []
    page_hit = result.extracted.get("page_text_hit")
    page_url = result.extracted.get("url")

    candidates: list[dict[str, Any]] = list(matches)
    if not candidates and page_hit and page_url:
        candidates.append({"title": "Page text match", "url": page_url})

    for m in candidates:
        url = m.get("url")
        if not url:
            continue
        # de-dupe by external_url
        existing = session.exec(
            select(Listing).where(
                Listing.profile_id == profile_id,
                Listing.broker_id == broker_id,
                Listing.external_url == url,
            )
        ).first()
        if existing:
            existing.last_seen_at = datetime.now(timezone.utc)
            if existing.status in (ListingStatus.removed, ListingStatus.ignored):
                existing.status = ListingStatus.relisted
            session.add(existing)
            continue

        listing = Listing(
            profile_id=profile_id,
            broker_id=broker_id,
            external_url=url,
            match_confidence=0.75 if get_settings().dry_run else 0.7,
            matched_fields_json={"title": m.get("title"), "source": "automation"},
            status=ListingStatus.found,
            raw_snapshot_path=(result.evidence_paths[0] if result.evidence_paths else None),
        )
        session.add(listing)
        session.flush()
        created.append(listing.id)
        _create_human_task(
            session,
            title=f"Review finding on {broker_id}",
            instructions=(
                f"Automation found a possible listing.\n\n"
                f"URL: {url}\n"
                f"Title: {m.get('title')}\n\n"
                "Confirm it is you, then run opt-out or generate a legal letter."
            ),
            listing_id=listing.id,
            job_id=job_id,
            deep_link=url,
            priority=TaskPriority.high,
            evidence=result.evidence_paths,
        )
        log_event(
            session,
            action="listing.found_automation",
            actor="system",
            entity_type="listing",
            entity_id=listing.id,
            detail={"broker_id": broker_id, "url": url},
        )

    session.commit()
    return created


async def _job_full_scan(session: Session, job: Job) -> Job:
    profile_id = job.profile_id
    profiles: list[Profile]
    if profile_id:
        p = session.get(Profile, profile_id)
        profiles = [p] if p else []
    else:
        profiles = list(
            session.exec(select(Profile).where(Profile.archived_at.is_(None))).all()
        )

    if not profiles:
        return finish_job(session, job, status=JobStatus.failed, error="no profiles")

    brokers = list(
        session.exec(select(Broker).where(Broker.status == BrokerStatus.enabled)).all()
    )
    child_ids: list[str] = []
    skipped: list[dict[str, str]] = []
    for profile in profiles:
        markets = profile_market_countries(session, profile.id)
        for broker in brokers:
            if not broker_matches_profile(broker, markets):
                skipped.append(
                    {
                        "profile_id": profile.id,
                        "broker_id": broker.id,
                        "reason": "market_mismatch",
                    }
                )
                continue
            child = enqueue_job(
                session,
                job_type=JobType.targeted_search,
                profile_id=profile.id,
                broker_id=broker.id,
                priority=broker.priority,
                payload={
                    "parent_job_id": job.id,
                    "markets": sorted(markets),
                    "broker_countries": list(broker.countries_json or []),
                },
            )
            child_ids.append(child.id)
    session.commit()
    return finish_job(
        session,
        job,
        status=JobStatus.succeeded,
        payload_update={
            "enqueued_searches": child_ids,
            "count": len(child_ids),
            "skipped_market_mismatch": len(skipped),
        },
    )


async def _job_opt_out(session: Session, job: Job) -> Job:
    if not job.listing_id:
        return finish_job(session, job, status=JobStatus.failed, error="listing_id required")

    listing = session.get(Listing, job.listing_id)
    if not listing:
        return finish_job(session, job, status=JobStatus.failed, error="listing not found")

    loader = _loader()
    playbooks = {p.id: p for p in loader.load_all()}
    pb = playbooks.get(listing.broker_id)
    if not pb:
        return finish_job(session, job, status=JobStatus.failed, error="playbook missing")

    method = (pb.opt_out or {}).get("method", "human")
    steps = (pb.opt_out or {}).get("steps") or []

    if method == "human" or not steps or (len(steps) == 1 and steps[0].get("action") == "human"):
        _create_human_task(
            session,
            title=f"Opt-out manually: {pb.name}",
            instructions=(
                f"Automated opt-out is not available for `{pb.id}`.\n\n"
                f"Listing: {listing.external_url or listing.id}\n"
                f"Opt-out URL: {pb.opt_out_url or 'see site'}\n\n"
                "Use Letters page for CCPA/GDPR text if needed."
            ),
            listing_id=listing.id,
            job_id=job.id,
            deep_link=pb.opt_out_url or listing.external_url,
        )
        listing.status = ListingStatus.human_required
        session.add(listing)
        session.commit()
        await notify(
            NotifyKind.human_required,
            f"Opt-out needs you: {pb.name}",
            listing.external_url or listing.id,
        )
        return finish_job(session, job, status=JobStatus.needs_human)

    result = await _run_playbook_section(
        session,
        playbook=pb,
        section="opt_out",
        profile_id=listing.profile_id,
        job_id=job.id,
        extra_ctx={"listing_url": listing.external_url or ""},
    )

    attempt = OptOutAttempt(
        listing_id=listing.id,
        method=OptOutMethod.form,
        status="submitted" if result.ok else "failed",
        evidence_paths_json=result.evidence_paths,
        error_message=result.error,
        playbook_step_failed=result.failed_step,
        solver_used=any(s.action == "solve_captcha" and s.ok for s in result.steps),
        completed_at=datetime.now(timezone.utc) if result.ok else None,
    )
    session.add(attempt)

    if result.needs_human:
        listing.status = ListingStatus.human_required
        session.add(listing)
        _create_human_task(
            session,
            title=f"Opt-out needs human: {pb.name}",
            instructions=(
                f"Failed step: {result.failed_step}\n"
                f"{result.error or '; '.join(result.human_messages)}\n\n"
                f"URL: {listing.external_url}"
            ),
            listing_id=listing.id,
            job_id=job.id,
            deep_link=listing.external_url,
            evidence=result.evidence_paths,
        )
        session.commit()
        await notify(
            NotifyKind.human_required,
            f"Opt-out needs help: {pb.name}",
            result.error or "see human tasks",
        )
        return finish_job(
            session,
            job,
            status=JobStatus.needs_human,
            error=result.error,
            payload_update={"evidence": result.evidence_paths},
        )

    if not result.ok:
        listing.status = ListingStatus.failed
        session.add(listing)
        session.commit()
        return requeue_or_fail(session, job, result.error or "opt-out failed")

    listing.status = ListingStatus.opt_out_submitted
    broker = session.get(Broker, listing.broker_id)
    days = broker.expected_processing_days if broker else 14
    listing.next_recheck_at = datetime.now(timezone.utc) + timedelta(days=days)
    session.add(listing)
    # schedule recheck job
    enqueue_job(
        session,
        job_type=JobType.recheck,
        profile_id=listing.profile_id,
        broker_id=listing.broker_id,
        listing_id=listing.id,
        scheduled_for=listing.next_recheck_at,
        priority=40,
    )
    session.commit()
    return finish_job(
        session,
        job,
        status=JobStatus.succeeded,
        payload_update={"evidence": result.evidence_paths, "recheck_days": days},
    )


async def _job_recheck(session: Session, job: Job) -> Job:
    if not job.listing_id:
        return finish_job(session, job, status=JobStatus.failed, error="listing_id required")
    listing = session.get(Listing, job.listing_id)
    if not listing:
        return finish_job(session, job, status=JobStatus.failed, error="listing missing")

    # Simple recheck: open URL + extract name presence
    if not listing.external_url:
        _create_human_task(
            session,
            title="Recheck listing (no URL)",
            instructions=f"Listing {listing.id} has no URL — verify manually.",
            listing_id=listing.id,
            job_id=job.id,
        )
        session.commit()
        return finish_job(session, job, status=JobStatus.needs_human)

    ctx = load_profile_context(session, listing.profile_id)
    steps = [
        {"name": "open", "action": "goto", "url": listing.external_url},
        {"name": "shot", "action": "screenshot"},
        {"name": "extract", "action": "extract"},
    ]
    async with browser_page() as (_c, page):
        if page is not None:
            await try_stealth(page)
        result = await run_steps(steps, page=page, ctx=ctx, job_id=job.id)

    still_there = bool(
        result.extracted.get("page_text_hit")
        or result.extracted.get("matches")
        or result.extracted.get("dry_run_matches")
    )
    # In dry-run, extract always invents a match — treat dry-run recheck as still pending
    if get_settings().dry_run:
        listing.next_recheck_at = datetime.now(timezone.utc) + timedelta(days=30)
        session.add(listing)
        session.commit()
        return finish_job(
            session,
            job,
            status=JobStatus.succeeded,
            payload_update={"dry_run": True, "evidence": result.evidence_paths},
        )

    if still_there and listing.status in (
        ListingStatus.opt_out_submitted,
        ListingStatus.pending_removal,
        ListingStatus.removed,
    ):
        listing.status = ListingStatus.relisted
        session.add(listing)
        _create_human_task(
            session,
            title=f"Possible re-listing: {listing.broker_id}",
            instructions=(
                f"Recheck found profile signals still on page.\n\nURL: {listing.external_url}"
            ),
            listing_id=listing.id,
            job_id=job.id,
            deep_link=listing.external_url,
            evidence=result.evidence_paths,
        )
        enqueue_job(
            session,
            job_type=JobType.opt_out,
            profile_id=listing.profile_id,
            broker_id=listing.broker_id,
            listing_id=listing.id,
            priority=80,
        )
        session.commit()
        await notify(
            NotifyKind.finding,
            f"Re-listing suspected: {listing.broker_id}",
            listing.external_url or listing.id,
        )
    elif not still_there:
        listing.status = ListingStatus.removed
        listing.removed_at = datetime.now(timezone.utc)
        listing.next_recheck_at = datetime.now(timezone.utc) + timedelta(days=90)
        session.add(listing)
        enqueue_job(
            session,
            job_type=JobType.recheck,
            profile_id=listing.profile_id,
            broker_id=listing.broker_id,
            listing_id=listing.id,
            scheduled_for=listing.next_recheck_at,
            priority=20,
        )
        session.commit()
    else:
        listing.next_recheck_at = datetime.now(timezone.utc) + timedelta(days=30)
        session.add(listing)
        session.commit()

    return finish_job(
        session,
        job,
        status=JobStatus.succeeded if result.ok or still_there else JobStatus.failed,
        error=result.error,
        payload_update={"still_there": still_there, "evidence": result.evidence_paths},
    )


def enqueue_full_scan(session: Session, profile_id: str | None = None) -> Job:
    return enqueue_job(
        session,
        job_type=JobType.full_scan,
        profile_id=profile_id,
        priority=60,
        payload={"source": "api"},
    )


def enqueue_opt_out(session: Session, listing_id: str) -> Job:
    listing = session.get(Listing, listing_id)
    if not listing:
        raise ValueError("listing not found")
    return enqueue_job(
        session,
        job_type=JobType.opt_out,
        profile_id=listing.profile_id,
        broker_id=listing.broker_id,
        listing_id=listing.id,
        priority=70,
    )


def snapshot_exposure(session: Session, profile_id: str) -> None:
    from app.models.tables import ExposureSnapshot, HumanTask

    listings = list(
        session.exec(select(Listing).where(Listing.profile_id == profile_id)).all()
    )
    open_tasks = list(
        session.exec(select(HumanTask).where(HumanTask.status == TaskStatus.open)).all()
    )
    data = compute_exposure_score(listings, open_tasks)
    session.add(
        ExposureSnapshot(
            profile_id=profile_id,
            active_listings=int(data["active_listings"]),
            pending=int(data["pending"]),
            human_required=int(data["human_required"]),
            score=int(data["score"]),
        )
    )
    session.commit()
