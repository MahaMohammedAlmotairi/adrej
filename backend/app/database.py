"""Database engine, session factory, and declarative base."""

from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

BACKEND_DIR = Path(__file__).resolve().parent.parent
DATABASE_PATH = BACKEND_DIR / "adrej.db"
DATABASE_URL = f"sqlite:///{DATABASE_PATH.as_posix()}"

# check_same_thread=False lets FastAPI use the connection across threads.
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def init_db() -> None:
    """Upgrade older tables, then create all tables that do not exist yet."""
    from app import models  # noqa: F401  (registers models on Base.metadata)
    from app.migrations import add_missing_columns, upgrade_companies_table

    upgrade_companies_table(engine)
    add_missing_columns(engine)
    Base.metadata.create_all(bind=engine)


def get_session_factory() -> sessionmaker:
    """FastAPI dependency: the session factory for work that runs after the response (background tasks)."""
    return SessionLocal


def get_db():
    """FastAPI dependency that yields a session and always closes it."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
