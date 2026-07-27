"""Exposure score formula v1 — transparent and documented in the UI."""

from app.models.enums import ListingStatus, TaskStatus
from app.models.tables import HumanTask, Listing


def compute_exposure_score(
    listings: list[Listing],
    open_human_tasks: list[HumanTask],
) -> dict[str, int | str]:
    """
    score = 100
      - 15 * high_confidence_active
      - 8  * medium_confidence_active
      - 5  * human_required_open
      - 3  * pending_overdue_proxy (pending statuses)

    Active = not removed/ignored.
    High confidence = match_confidence >= 0.8
    Medium = 0.4 <= confidence < 0.8
    """
    active_statuses = {
        ListingStatus.found,
        ListingStatus.opt_out_submitted,
        ListingStatus.pending_removal,
        ListingStatus.relisted,
        ListingStatus.human_required,
        ListingStatus.failed,
    }
    pending_statuses = {
        ListingStatus.opt_out_submitted,
        ListingStatus.pending_removal,
    }

    high = 0
    medium = 0
    pending = 0
    active = 0

    for listing in listings:
        if listing.status not in active_statuses:
            continue
        active += 1
        if listing.status in pending_statuses:
            pending += 1
        if listing.match_confidence >= 0.8:
            high += 1
        elif listing.match_confidence >= 0.4:
            medium += 1

    human_open = sum(1 for t in open_human_tasks if t.status == TaskStatus.open)

    score = 100 - (15 * high) - (8 * medium) - (5 * human_open) - (3 * pending)
    score = max(0, min(100, score))

    return {
        "score": score,
        "active_listings": active,
        "pending": pending,
        "human_required": human_open,
        "formula_version": "v1",
    }
