from app.models.enums import ListingStatus, TaskStatus
from app.models.tables import HumanTask, Listing
from app.services.scoring import compute_exposure_score


def test_perfect_score_with_no_data():
    result = compute_exposure_score([], [])
    assert result["score"] == 100
    assert result["active_listings"] == 0


def test_high_confidence_listing_penalizes():
    listing = Listing(
        profile_id="p1",
        broker_id="manual_optout",
        match_confidence=0.95,
        status=ListingStatus.found,
    )
    result = compute_exposure_score([listing], [])
    assert result["score"] == 85  # 100 - 15


def test_human_task_and_pending():
    listings = [
        Listing(
            profile_id="p1",
            broker_id="manual_optout",
            match_confidence=0.5,
            status=ListingStatus.pending_removal,
        )
    ]
    tasks = [HumanTask(title="Do something", status=TaskStatus.open)]
    result = compute_exposure_score(listings, tasks)
    # 100 - 8 (medium) - 5 (human) - 3 (pending) = 84
    assert result["score"] == 84


def test_removed_listings_ignored():
    listing = Listing(
        profile_id="p1",
        broker_id="manual_optout",
        match_confidence=1.0,
        status=ListingStatus.removed,
    )
    result = compute_exposure_score([listing], [])
    assert result["score"] == 100
