import logging
import os
import re

# Set before the app loads settings: real environment variables win over backend/.env,
# so tests always use the console backend and never send real email.
os.environ["EMAIL_BACKEND"] = "console"
os.environ["OTP_SECRET"] = "test-otp-secret"
# A random key per test run: uploads and document text are stored encrypted (app/services/crypto.py).
from cryptography.fernet import Fernet  # noqa: E402

os.environ["FILE_ENCRYPTION_KEY"] = Fernet.generate_key().decode()

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.database import Base, get_db, get_session_factory  # noqa: E402
from app.main import app  # noqa: E402
from app.services.email_sender import ConsoleEmailBackend, get_email_backend  # noqa: E402


@pytest.fixture(autouse=True)
def no_openai(monkeypatch):
    """Tests never call the OpenAI API, even when backend/.env has a key."""
    monkeypatch.setattr("app.services.ai_evaluation.openai_client", lambda: None)


@pytest.fixture
def db_factory():
    """A fresh in-memory database per test; the real adrej.db is never touched."""
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    yield sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    engine.dispose()


@pytest.fixture
def client(db_factory):
    def override_get_db():
        db = db_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_session_factory] = lambda: db_factory
    app.dependency_overrides[get_email_backend] = ConsoleEmailBackend
    # Not used as a context manager, so the app lifespan (which opens adrej.db) doesn't run.
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def inbox(caplog):
    """Reads OTP codes from the console email backend's log output."""
    caplog.set_level(logging.WARNING, logger="app.services.email_sender")

    class Inbox:
        def messages(self) -> list[str]:
            return [record.getMessage() for record in caplog.records if "[console email]" in record.getMessage()]

        def codes(self) -> list[str]:
            return [
                # Emails show the code as two groups ("482 913").
                "".join(re.search(r"\b(\d{3}) ?(\d{3})\b", record.getMessage()).groups())
                for record in caplog.records
                if "[console email]" in record.getMessage()
            ]

        def last_code(self) -> str:
            return self.codes()[-1]

    return Inbox()
