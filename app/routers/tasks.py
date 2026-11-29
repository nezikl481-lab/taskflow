from datetime import date, datetime, timedelta, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import case
from sqlmodel import Session, col, func, or_, select

from app.database import get_session
from app.models import Priority, Status, Task, User
from app.schemas import StatsOut, TaskCreate, TaskOut, TaskUpdate
from app.security import CurrentUser

router = APIRouter(prefix="/api/tasks", tags=["tasks"])
SessionDep = Annotated[Session, Depends(get_session)]

# for "ORDER BY priority": high first
PRIORITY_ORDER = case({Priority.high: 0, Priority.medium: 1, Priority.low: 2}, value=Task.priority)


def to_out(task: Task) -> TaskOut:
    out = TaskOut.model_validate(task)
    out.overdue = bool(task.due_date and task.due_date < date.today() and task.status != Status.done)
    return out


def get_own_task(session: Session, task_id: int, user: User) -> Task:
    task = session.get(Task, task_id)
    # 404 (not 403) for tasks of other users: don't reveal that the id exists
    if task is None or task.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Task not found")
    return task


@router.get("", response_model=list[TaskOut])
def list_tasks(
    user: CurrentUser,
    session: SessionDep,
    status_: Annotated[Status | None, Query(alias="status")] = None,
    priority: Priority | None = None,
    q: Annotated[str | None, Query(max_length=60)] = None,
    sort: Literal["created", "due", "priority"] = "created",
):
    query = select(Task).where(Task.user_id == user.id)
    if status_:
        query = query.where(Task.status == status_)
    if priority:
        query = query.where(Task.priority == priority)
    if q:
        query = query.where(or_(col(Task.title).ilike(f"%{q}%"), col(Task.description).ilike(f"%{q}%")))
    if sort == "due":
        # tasks without a deadline go to the end
        query = query.order_by(col(Task.due_date).is_(None), Task.due_date)
    elif sort == "priority":
        query = query.order_by(PRIORITY_ORDER, Task.due_date)
    else:
        query = query.order_by(col(Task.created_at).desc())
    return [to_out(t) for t in session.exec(query).all()]


@router.post("", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
def create_task(data: TaskCreate, user: CurrentUser, session: SessionDep):
    task = Task(user_id=user.id, **data.model_dump())
    if task.status == Status.done:
        task.completed_at = datetime.now(timezone.utc)
    session.add(task)
    session.commit()
    session.refresh(task)
    return to_out(task)


@router.get("/stats", response_model=StatsOut)
def stats(user: CurrentUser, session: SessionDep):
    """Counts for the dashboard, calculated by the database with GROUP BY."""
    rows = session.exec(
        select(Task.status, func.count()).where(Task.user_id == user.id).group_by(Task.status)
    ).all()
    counts = {s: 0 for s in Status} | {s: n for s, n in rows}
    overdue = session.exec(
        select(func.count()).where(
            Task.user_id == user.id, Task.status != Status.done, Task.due_date < date.today()
        )
    ).one()
    week_ago = datetime.now(timezone.utc) - timedelta(days=7)
    done_recent = session.exec(
        select(func.count()).where(Task.user_id == user.id, Task.completed_at >= week_ago)
    ).one()
    return StatsOut(
        total=sum(counts.values()), todo=counts[Status.todo], in_progress=counts[Status.in_progress],
        done=counts[Status.done], overdue=overdue, done_last_7_days=done_recent,
    )


@router.get("/{task_id}", response_model=TaskOut)
def get_task(task_id: int, user: CurrentUser, session: SessionDep):
    return to_out(get_own_task(session, task_id, user))


@router.patch("/{task_id}", response_model=TaskOut)
def update_task(task_id: int, data: TaskUpdate, user: CurrentUser, session: SessionDep):
    task = get_own_task(session, task_id, user)
    changes = data.model_dump(exclude_unset=True)  # only the fields the client sent
    if "status" in changes and changes["status"] != task.status:
        task.completed_at = datetime.now(timezone.utc) if changes["status"] == Status.done else None
    for field, value in changes.items():
        setattr(task, field, value)
    task.updated_at = datetime.now(timezone.utc)
    session.add(task)
    session.commit()
    session.refresh(task)
    return to_out(task)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(task_id: int, user: CurrentUser, session: SessionDep):
    session.delete(get_own_task(session, task_id, user))
    session.commit()
