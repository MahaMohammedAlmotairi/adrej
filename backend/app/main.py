"""Adrej backend entry point."""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import auth_models  # noqa: F401  (registers auth tables for create_all)
from app.database import SessionLocal, init_db
from app.routes import (
    assessments,
    auth,
    companies,
    document_types,
    documents,
    health,
    profile,
    requirements,
)
from app.services.assessment import fail_unfinished_assessments
from app.services.storage import UPLOAD_DIR


@asynccontextmanager
async def lifespan(app: FastAPI):
    UPLOAD_DIR.mkdir(exist_ok=True)
    init_db()
    with SessionLocal() as db:
        fail_unfinished_assessments(db)
    yield


app = FastAPI(
    title="Adrej API",
    description="AI-Powered IPO Readiness Evaluation System",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(health.router)
app.include_router(requirements.router)
app.include_router(companies.router)
app.include_router(document_types.router)
app.include_router(documents.router)
app.include_router(auth.router)
app.include_router(profile.router)
app.include_router(assessments.router)
