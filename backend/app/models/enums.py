from enum import Enum


class IdentifierKind(str, Enum):
    full_name = "full_name"
    alias = "alias"
    email = "email"
    phone = "phone"
    address = "address"
    dob = "dob"
    relative_name = "relative_name"
    username = "username"


class BrokerStatus(str, Enum):
    enabled = "enabled"
    disabled = "disabled"
    broken = "broken"


class ListingStatus(str, Enum):
    found = "found"
    opt_out_submitted = "opt_out_submitted"
    pending_removal = "pending_removal"
    removed = "removed"
    relisted = "relisted"
    human_required = "human_required"
    failed = "failed"
    ignored = "ignored"


class JobType(str, Enum):
    full_scan = "full_scan"
    targeted_search = "targeted_search"
    opt_out = "opt_out"
    recheck = "recheck"
    health_check = "health_check"


class JobStatus(str, Enum):
    queued = "queued"
    running = "running"
    succeeded = "succeeded"
    failed = "failed"
    cancelled = "cancelled"
    needs_human = "needs_human"


class TaskPriority(str, Enum):
    low = "low"
    normal = "normal"
    high = "high"
    urgent = "urgent"


class TaskStatus(str, Enum):
    open = "open"
    in_progress = "in_progress"
    done = "done"
    dismissed = "dismissed"


class OptOutMethod(str, Enum):
    form = "form"
    email = "email"
    mail = "mail"
    api = "api"
    human = "human"


class NotificationEvent(str, Enum):
    finding = "finding"
    human_required = "human_required"
    monthly_summary = "monthly_summary"
    system_error = "system_error"
