from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from sqlmodel import Session

from app.database import create_tables, engine
from app.routers import auth, tasks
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
    description="Task tracker with user accounts: register, log in, manage your own tasks.",
    version="1.0.0",
    lifespan=lifespan,
)
app.include_router(auth.router)
app.include_router(tasks.router)
app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")
