from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import TaskPriority, TaskStatus


class HumanTaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    instructions_md: str = ""
    priority: TaskPriority = TaskPriority.normal
    listing_id: str | None = None
    job_id: str | None = None
    deep_link_url: str | None = None


class HumanTaskResolve(BaseModel):
    status: TaskStatus = TaskStatus.done
    resolution_notes: str | None = None


class HumanTaskRead(BaseModel):
    id: str
    listing_id: str | None
    job_id: str | None
    title: str
    instructions_md: str
    status: TaskStatus
    priority: TaskPriority
    evidence_paths_json: list[str]
    deep_link_url: str | None
    resolution_notes: str | None
    created_at: datetime
    resolved_at: datetime | None

    model_config = {"from_attributes": True}
