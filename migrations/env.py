"""Alembic environment: connects migrations to the app's engine and models."""

from logging.config import fileConfig

from alembic import context
from sqlmodel import SQLModel

import app.models  # noqa: F401  (registers all tables in SQLModel.metadata)
from app.database import IS_SQLITE, engine

config = context.config
if config.config_file_name is not None and not config.attributes.get("skip_logging"):
    fileConfig(config.config_file_name, disable_existing_loggers=False)

# what the database SHOULD look like; autogenerate compares it with what it IS
target_metadata = SQLModel.metadata


def run_migrations_offline() -> None:
    """'alembic upgrade head --sql': print the SQL instead of running it."""
    context.configure(url=str(engine.url), target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    with engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            # SQLite cannot ALTER most columns: "batch mode" rebuilds the table instead
            render_as_batch=IS_SQLITE,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
