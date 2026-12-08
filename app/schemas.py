from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models import Priority, Status


class RegisterIn(BaseModel):
    email: EmailStr
    name: str = Field(min_length=2, max_length=60)
    password: str = Field(min_length=8, max_length=128)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    name: str
    avatar_version: int = 0


class AuthOut(BaseModel):
    token: str
    user: UserOut


class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=2000)
    status: Status = Status.todo
    priority: Priority = Priority.medium
    due_date: date | None = None


class TaskUpdate(BaseModel):
    """PATCH body: every field is optional, only sent fields are changed."""
    title: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    status: Status | None = None
    priority: Priority | None = None
    due_date: date | None = None


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    description: str
    status: Status
    priority: Priority
    due_date: date | None
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None
    overdue: bool = False


class StatsOut(BaseModel):
    total: int
    todo: int
    in_progress: int
    done: int
    overdue: int
    done_last_7_days: int


HEX_COLOR = r"^#[0-9a-fA-F]{6}$"


class HabitCreate(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    emoji: str = Field(default="✅", min_length=1, max_length=8)
    color: str = Field(default="#4f46e5", pattern=HEX_COLOR)


class HabitUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=60)
    emoji: str | None = Field(default=None, min_length=1, max_length=8)
    color: str | None = Field(default=None, pattern=HEX_COLOR)


class HabitOut(BaseModel):
    id: int
    name: str
    emoji: str
    color: str
    done_today: bool
    current_streak: int       # days in a row up to today (or yesterday, if today is not done yet)
    best_streak: int
    total: int
    last_7: list[bool]        # oldest -> today
    rate_30: float            # share of the last 30 days that were done, 0..1


class HabitHistory(BaseModel):
    habit_id: int
    days: list[date]          # every day the habit was done in the requested period


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)


class AccountDelete(BaseModel):
    password: str
