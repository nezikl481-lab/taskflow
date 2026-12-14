"""Demo account with example tasks and habits, so visitors can try the app without registering."""

import random
from datetime import UTC, date, datetime, timedelta

from sqlmodel import Session, select

from app.models import Habit, HabitCheck, Priority, Status, Task, User
from app.security import hash_password

DEMO_EMAIL = "demo@taskflow.dev"
DEMO_PASSWORD = "demo1234"

DEMO_TASKS = [
    ("Prepare CV in English", "Add new projects and the GitHub link.", Status.done, Priority.high, -3),
    ("Learn SQL JOINs", "INNER, LEFT, RIGHT. Practise on the hotel database.", Status.in_progress, Priority.medium, 2),
    (
        "Write tests for the cafe API",
        "Reservation conflicts, opening hours, validation.",
        Status.in_progress,
        Priority.high,
        1,
    ),
    ("Deploy projects to Render", "", Status.todo, Priority.high, 4),
    ("Read about Docker", "Images, containers, docker-compose.", Status.todo, Priority.low, None),
    ("Update LinkedIn profile", "Headline, About, Projects section.", Status.todo, Priority.medium, -1),
    ("Polish lesson", "Vocabulary for job interviews.", Status.todo, Priority.low, 6),
    ("Fix mobile menu on the hotel site", "", Status.done, Priority.medium, -6),
]

# name, emoji, colour, how often it was done in the past (0..1)
DEMO_HABITS = [
    ("Code 1 hour", "💻", "#4f46e5", 0.85),
    ("LeetCode task", "🧩", "#0ea5e9", 0.6),
    ("Read 20 pages", "📚", "#f59e0b", 0.7),
    ("Polish words", "🇵🇱", "#ef4444", 0.5),
    ("Walk 8 000 steps", "🚶", "#10b981", 0.75),
]


def seed(session: Session) -> None:
    if session.exec(select(User).where(User.email == DEMO_EMAIL)).first():
        return
    user = User(email=DEMO_EMAIL, name="Demo User", password_hash=hash_password(DEMO_PASSWORD))
    session.add(user)
    session.flush()
    now = datetime.now(UTC)
    for title, desc, status, priority, due in DEMO_TASKS:
        session.add(
            Task(
                user_id=user.id,
                title=title,
                description=desc,
                status=status,
                priority=priority,
                due_date=date.today() + timedelta(days=due) if due is not None else None,
                completed_at=now - timedelta(days=1) if status == Status.done else None,
            )
        )
    rng = random.Random(7)  # fixed seed -> the same demo history every time
    for name, emoji, color, rate in DEMO_HABITS:
        habit = Habit(user_id=user.id, name=name, emoji=emoji, color=color)
        session.add(habit)
        session.flush()
        for i in range(1, 120):  # past days only: today is left for the visitor
            if rng.random() < rate or (i <= 6 and rate > 0.7):  # strong habits get a running streak
                session.add(HabitCheck(habit_id=habit.id, day=date.today() - timedelta(days=i)))
    session.commit()
