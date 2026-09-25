"""Adrej backend entry point."""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database import BACKEND_DIR, init_db
from app.routes import health, requirements

UPLOAD_DIR = BACKEND_DIR / "uploads"


@asynccontextmanager
async def lifespan(app: FastAPI):
    UPLOAD_DIR.mkdir(exist_ok=True)
    init_db()
    yield


app = FastAPI(
    title="Adrej API",
    description="AI-Powered IPO Readiness Evaluation System",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(health.router)
app.include_router(requirements.router)
