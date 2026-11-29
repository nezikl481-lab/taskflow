"""Demo account with example tasks, so visitors can try the app without registering."""

from datetime import date, datetime, timedelta, timezone

from sqlmodel import Session, select

from app.models import Priority, Status, Task, User
from app.security import hash_password

DEMO_EMAIL = "demo@taskflow.dev"
DEMO_PASSWORD = "demo1234"

DEMO_TASKS = [
    ("Prepare CV in English", "Add new projects and the GitHub link.", Status.done, Priority.high, -3),
    ("Learn SQL JOINs", "INNER, LEFT, RIGHT. Practise on the hotel database.", Status.in_progress, Priority.medium, 2),
    ("Write tests for the cafe API", "Reservation conflicts, opening hours, validation.", Status.in_progress, Priority.high, 1),
    ("Deploy projects to Render", "", Status.todo, Priority.high, 4),
    ("Read about Docker", "Images, containers, docker-compose.", Status.todo, Priority.low, None),
    ("Update LinkedIn profile", "Headline, About, Projects section.", Status.todo, Priority.medium, -1),
    ("Polish lesson", "Vocabulary for job interviews.", Status.todo, Priority.low, 6),
    ("Fix mobile menu on the hotel site", "", Status.done, Priority.medium, -6),
]


def seed(session: Session) -> None:
    if session.exec(select(User).where(User.email == DEMO_EMAIL)).first():
        return
    user = User(email=DEMO_EMAIL, name="Demo User", password_hash=hash_password(DEMO_PASSWORD))
    session.add(user)
    session.flush()
    now = datetime.now(timezone.utc)
    for title, desc, status, priority, due in DEMO_TASKS:
        session.add(Task(
            user_id=user.id, title=title, description=desc, status=status, priority=priority,
            due_date=date.today() + timedelta(days=due) if due is not None else None,
            completed_at=now - timedelta(days=1) if status == Status.done else None,
        ))
    session.commit()
