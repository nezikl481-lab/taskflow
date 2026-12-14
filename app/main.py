from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlmodel import Session

from app.database import engine, run_migrations
from app.routers import account, auth, habits, tasks
from app.seed import seed

FRONTEND = Path(__file__).resolve().parent.parent / "frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    run_migrations()  # create / update tables with Alembic
    with Session(engine) as session:
        seed(session)
    yield


app = FastAPI(
    title="TaskFlow API",
    description="Tasks and habits with user accounts: Kanban board, habit streaks, profile photo and GDPR tools.",
    version="2.0.0",
    lifespan=lifespan,
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@app.get("/api/health", tags=["health"])
def health():
    """Shows that the app can reach its database, and which one it is."""
    with engine.connect() as conn:
        version = conn.execute(
            text("SELECT sqlite_version()" if engine.dialect.name == "sqlite" else "SHOW server_version")
        ).scalar()
    return {"status": "ok", "database": engine.dialect.name, "version": version}


app.include_router(auth.router)
app.include_router(tasks.router)
app.include_router(habits.router)
app.include_router(account.router)
app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")
