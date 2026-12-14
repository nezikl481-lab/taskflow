from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlmodel import Session, select

from app import streaks
from app.database import get_session
from app.models import Habit, HabitCheck, User
from app.schemas import HabitCreate, HabitHistory, HabitOut, HabitUpdate
from app.security import CurrentUser

router = APIRouter(prefix="/api/habits", tags=["habits"])
SessionDep = Annotated[Session, Depends(get_session)]
MAX_HABITS = 20


def own_habit(session: Session, habit_id: int, user: User) -> Habit:
    habit = session.get(Habit, habit_id)
    if habit is None or habit.user_id != user.id:  # 404 for other users' habits: don't reveal they exist
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Habit not found")
    return habit


def checked_days(session: Session, habit_id: int) -> set[date]:
    return set(session.exec(select(HabitCheck.day).where(HabitCheck.habit_id == habit_id)).all())


def to_out(habit: Habit, days: set[date], today: date) -> HabitOut:
    last_30 = streaks.last_n(days, today, 30)
    return HabitOut(
        id=habit.id,
        name=habit.name,
        emoji=habit.emoji,
        color=habit.color,
        done_today=today in days,
        current_streak=streaks.current_streak(days, today),
        best_streak=streaks.best_streak(days),
        total=len(days),
        last_7=streaks.last_n(days, today, 7),
        rate_30=round(sum(last_30) / 30, 3),
    )


@router.get("", response_model=list[HabitOut])
def list_habits(user: CurrentUser, session: SessionDep, today: date | None = None):
    """`today` comes from the browser, so the user's own time zone decides what "today" is."""
    today = today or date.today()
    habits = session.exec(select(Habit).where(Habit.user_id == user.id).order_by(Habit.id)).all()
    return [to_out(h, checked_days(session, h.id), today) for h in habits]


@router.post("", response_model=HabitOut, status_code=status.HTTP_201_CREATED)
def create_habit(data: HabitCreate, user: CurrentUser, session: SessionDep):
    count = len(session.exec(select(Habit.id).where(Habit.user_id == user.id)).all())
    if count >= MAX_HABITS:
        raise HTTPException(422, f"You can have at most {MAX_HABITS} habits")
    habit = Habit(user_id=user.id, **data.model_dump())
    session.add(habit)
    session.commit()
    session.refresh(habit)
    return to_out(habit, set(), date.today())


@router.patch("/{habit_id}", response_model=HabitOut)
def update_habit(habit_id: int, data: HabitUpdate, user: CurrentUser, session: SessionDep):
    habit = own_habit(session, habit_id, user)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(habit, field, value)
    session.add(habit)
    session.commit()
    return to_out(habit, checked_days(session, habit.id), date.today())


@router.delete("/{habit_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_habit(habit_id: int, user: CurrentUser, session: SessionDep):
    habit = own_habit(session, habit_id, user)
    for check in session.exec(select(HabitCheck).where(HabitCheck.habit_id == habit.id)).all():
        session.delete(check)
    session.delete(habit)
    session.commit()


@router.post("/{habit_id}/toggle", response_model=HabitOut)
def toggle_day(
    habit_id: int, user: CurrentUser, session: SessionDep, day: date | None = None, today: date | None = None
):
    """Check or uncheck one day. Future days and days older than a year are not allowed."""
    today = today or date.today()
    day = day or today
    if day > today or day < today - timedelta(days=365):
        raise HTTPException(422, "You can only mark days from the last year up to today")
    habit = own_habit(session, habit_id, user)
    existing = session.exec(select(HabitCheck).where(HabitCheck.habit_id == habit.id, HabitCheck.day == day)).first()
    if existing:
        session.delete(existing)
    else:
        session.add(HabitCheck(habit_id=habit.id, day=day))
    session.commit()
    return to_out(habit, checked_days(session, habit.id), today)


@router.get("/{habit_id}/history", response_model=HabitHistory)
def history(
    habit_id: int,
    user: CurrentUser,
    session: SessionDep,
    weeks: Annotated[int, Query(ge=1, le=53)] = 18,
    today: date | None = None,
):
    """Days for the activity map (like the GitHub contribution graph)."""
    today = today or date.today()
    habit = own_habit(session, habit_id, user)
    since = today - timedelta(weeks=weeks)
    days = session.exec(
        select(HabitCheck.day).where(HabitCheck.habit_id == habit.id, HabitCheck.day >= since).order_by(HabitCheck.day)
    ).all()
    return HabitHistory(habit_id=habit.id, days=list(days))
