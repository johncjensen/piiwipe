
from pydantic import BaseModel

from app.schemas.tasks import HumanTaskRead


class DashboardSummary(BaseModel):
    exposure_score: int
    profiles_count: int
    active_listings: int
    pending_opt_outs: int
    human_required_open: int
    brokers_enabled: int
    brokers_total: int
    recent_tasks: list[HumanTaskRead]
    formula_version: str = "v1"
    primary_profile_id: str | None = None
    needs_onboarding: bool = False
    jobs_queued: int = 0
    jobs_running: int = 0
    automation_enabled: bool = True
    dry_run: bool = False
