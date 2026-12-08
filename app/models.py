from datetime import date, datetime, timezone
from enum import Enum

from sqlalchemy import Column, LargeBinary, UniqueConstraint
from sqlmodel import Field, SQLModel


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Status(str, Enum):
    todo = "todo"
    in_progress = "in_progress"
    done = "done"


class Priority(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"


class User(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    email: str = Field(index=True, unique=True)
    name: str
    password_hash: str
    created_at: datetime = Field(default_factory=utc_now)
    # profile photo: a small square JPEG (256 px) stored in the database, without EXIF metadata
    avatar: bytes | None = Field(default=None, sa_column=Column(LargeBinary, nullable=True))
    avatar_version: int = 0      # changes on every upload, so browsers load the new picture


class AuthToken(SQLModel, table=True):
    """Login sessions. Only a SHA-256 hash of the token is stored, so a leaked
    database does not let anyone log in."""

    id: int | None = Field(default=None, primary_key=True)
    token_hash: str = Field(index=True, unique=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    expires_at: datetime


class Task(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    title: str
    description: str = ""
    status: Status = Field(default=Status.todo, index=True)
    priority: Priority = Priority.medium
    due_date: date | None = None
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
    completed_at: datetime | None = None


class Habit(SQLModel, table=True):
    """Something the user wants to do every day, e.g. "Read 20 pages"."""

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    name: str
    emoji: str = "✅"
    color: str = "#4f46e5"
    created_at: datetime = Field(default_factory=utc_now)


class HabitCheck(SQLModel, table=True):
    """One row = the habit was done on that day. The unique constraint makes
    a second check for the same day impossible at the database level."""

    __table_args__ = (UniqueConstraint("habit_id", "day"),)

    id: int | None = Field(default=None, primary_key=True)
    habit_id: int = Field(foreign_key="habit.id", index=True)
    day: date = Field(index=True)
