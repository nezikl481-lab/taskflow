"""Migrations must match the models and must work in both directions."""

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlmodel import Session, SQLModel

from app.database import alembic_config, engine
from app.seed import seed


def test_models_and_migrations_are_in_sync(client):
    """If someone changes a model but forgets 'alembic revision --autogenerate', this fails."""
    with engine.connect() as conn:
        ctx = MigrationContext.configure(conn, opts={"compare_type": True})
        diff = compare_metadata(ctx, SQLModel.metadata)
    assert diff == [], f"models differ from migrations: {diff}"


def test_downgrade_and_upgrade_again(client):
    cfg = alembic_config()
    cfg.attributes["skip_logging"] = True
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    with Session(engine) as session:  # put the demo account back for the other tests
        seed(session)
    # the app still works on the re-created schema
    r = client.post("/api/auth/register", json={"email": "again@example.com", "name": "Again", "password": "secret123"})
    assert r.status_code == 201
