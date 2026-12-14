import os
from collections.abc import Iterator
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlmodel import Session, create_engine

ROOT = Path(__file__).resolve().parent.parent


def normalize_url(url: str) -> str:
    """Hosting panels (Render, Heroku...) give 'postgres://' or 'postgresql://'.
    SQLAlchemy needs the driver name: we use psycopg 3."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix) :]
    return url


# PostgreSQL in production (DATABASE_URL from the hosting), SQLite file for quick local runs.
DATABASE_URL = normalize_url(os.getenv("DATABASE_URL", "sqlite:///./taskflow.db"))
IS_SQLITE = DATABASE_URL.startswith("sqlite")

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if IS_SQLITE else {},
    pool_pre_ping=not IS_SQLITE,  # free Postgres closes idle connections: test before use
)


def alembic_config() -> Config:
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    return cfg


def run_migrations() -> None:
    """Bring the database schema up to date ("alembic upgrade head").
    Runs on every start: already applied migrations are skipped."""
    command.upgrade(alembic_config(), "head")


def get_session() -> Iterator[Session]:
    with Session(engine) as session:
        yield session
