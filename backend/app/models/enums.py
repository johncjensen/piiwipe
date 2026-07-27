from enum import StrEnum


class IdentifierKind(StrEnum):
    full_name = "full_name"
    alias = "alias"
    email = "email"
    phone = "phone"
    address = "address"
    dob = "dob"
    relative_name = "relative_name"
    username = "username"


class BrokerStatus(StrEnum):
    enabled = "enabled"
    disabled = "disabled"
    broken = "broken"


class ListingStatus(StrEnum):
    found = "found"
    opt_out_submitted = "opt_out_submitted"
    pending_removal = "pending_removal"
    removed = "removed"
    relisted = "relisted"
    human_required = "human_required"
    failed = "failed"
    ignored = "ignored"


class JobType(StrEnum):
    full_scan = "full_scan"
    targeted_search = "targeted_search"
    opt_out = "opt_out"
    recheck = "recheck"
    health_check = "health_check"


class JobStatus(StrEnum):
    queued = "queued"
    running = "running"
    succeeded = "succeeded"
    failed = "failed"
    cancelled = "cancelled"
    needs_human = "needs_human"


class TaskPriority(StrEnum):
    low = "low"
    normal = "normal"
    high = "high"
    urgent = "urgent"


class TaskStatus(StrEnum):
    open = "open"
    in_progress = "in_progress"
    done = "done"
    dismissed = "dismissed"


class OptOutMethod(StrEnum):
    form = "form"
    email = "email"
    mail = "mail"
    api = "api"
    human = "human"


class NotificationEvent(StrEnum):
    finding = "finding"
    human_required = "human_required"
    monthly_summary = "monthly_summary"
    system_error = "system_error"
