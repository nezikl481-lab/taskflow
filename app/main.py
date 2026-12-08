from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from sqlmodel import Session

from app.database import create_tables, engine
from app.routers import account, auth, habits, tasks
from app.seed import seed

FRONTEND = Path(__file__).resolve().parent.parent / "frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_tables()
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


app.include_router(auth.router)
app.include_router(tasks.router)
app.include_router(habits.router)
app.include_router(account.router)
app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")
