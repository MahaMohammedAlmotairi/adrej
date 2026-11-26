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


def init_db(bind=None) -> None:
    """Upgrade older tables (and encrypt their plaintext document content), then create all tables that do not
    exist yet (e.g. policy_acceptances).

    bind defaults to the app's adrej.db engine; tests pass their own.
    """
    from app import auth_models, models  # noqa: F401  (registers the models on Base.metadata)
    from app.migrations import add_missing_columns, encrypt_existing_rows, upgrade_companies_table

    bind = bind or engine
    upgrade_companies_table(bind)
    add_missing_columns(bind)
    encrypt_existing_rows(bind)  # document content saved before encryption at rest
    Base.metadata.create_all(bind=bind)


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
