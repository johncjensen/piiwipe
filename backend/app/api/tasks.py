from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from app.db import get_session
from app.models.enums import TaskStatus
from app.models.tables import HumanTask
from app.schemas.tasks import HumanTaskCreate, HumanTaskRead, HumanTaskResolve
from app.services.audit import log_event

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.get("", response_model=list[HumanTaskRead])
def list_tasks(
    status_filter: TaskStatus | None = None,
    open_only: bool = False,
    session: Session = Depends(get_session),
) -> list[HumanTask]:
    stmt = select(HumanTask).order_by(HumanTask.created_at.desc())
    if open_only:
        stmt = stmt.where(HumanTask.status == TaskStatus.open)
    elif status_filter is not None:
        stmt = stmt.where(HumanTask.status == status_filter)
    return list(session.exec(stmt).all())


@router.post("", response_model=HumanTaskRead, status_code=status.HTTP_201_CREATED)
def create_task(
    body: HumanTaskCreate,
    session: Session = Depends(get_session),
) -> HumanTask:
    task = HumanTask(
        title=body.title.strip(),
        instructions_md=body.instructions_md,
        priority=body.priority,
        listing_id=body.listing_id,
        job_id=body.job_id,
        deep_link_url=body.deep_link_url,
    )
    session.add(task)
    log_event(
        session,
        action="task.created",
        entity_type="human_task",
        entity_id=None,
        detail={"title": task.title},
    )
    session.commit()
    session.refresh(task)
    # fix entity_id after commit has id
    log_event(
        session,
        action="task.created.confirmed",
        entity_type="human_task",
        entity_id=task.id,
    )
    session.commit()
    return task


@router.post("/{task_id}/resolve", response_model=HumanTaskRead)
def resolve_task(
    task_id: str,
    body: HumanTaskResolve,
    session: Session = Depends(get_session),
) -> HumanTask:
    task = session.get(HumanTask, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if body.status not in (TaskStatus.done, TaskStatus.dismissed):
        raise HTTPException(status_code=400, detail="Resolve status must be done or dismissed")

    task.status = body.status
    task.resolution_notes = body.resolution_notes
    task.resolved_at = datetime.now(timezone.utc)
    session.add(task)
    log_event(
        session,
        action="task.resolved",
        entity_type="human_task",
        entity_id=task.id,
        detail={"status": body.status.value},
    )
    session.commit()
    session.refresh(task)
    return task
