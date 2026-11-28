"""Shared set-up for the scripts that test the whole backend over HTTP (performance_test, system_test).

Starts the real FastAPI app on a local port with a temporary SQLite database (loaded with the real checklist) and
a temporary upload folder, so adrej.db and backend/uploads/ are never touched. Emails go to the console backend;
OtpInbox collects the one-time codes from its log lines, so a script can sign up and sign in like a user.
accept_policy() accepts the terms of use and privacy policy for a signed-in client, as the consent modal does:
without it the app refuses PUT /profile, uploads and POST /assessments (403 policy_not_accepted).

Import this module BEFORE anything from `app`: it sets the email backend, the OTP key and a temporary
FILE_ENCRYPTION_KEY (uploads and document text are stored encrypted) that the app reads at start-up.
"""

import json
import logging
import os
import re
import sys
import threading
import time
from pathlib import Path

os.environ["EMAIL_BACKEND"] = "console"
os.environ.setdefault("OTP_SECRET", "backend-test-secret")
# A fresh encryption key for the temporary database and upload folder (never the key in backend/.env).
from cryptography.fernet import Fernet  # noqa: E402

os.environ["FILE_ENCRYPTION_KEY"] = Fernet.generate_key().decode()

import pymupdf  # noqa: E402
import uvicorn  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app import auth_models  # noqa: E402,F401  (registers the auth tables)
from app import models  # noqa: E402,F401
from app.ai.evaluator import estimate_cost  # noqa: E402
from app.database import BACKEND_DIR, Base, get_db, get_session_factory  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Requirement  # noqa: E402
from app.services import storage  # noqa: E402
from app.services.email_sender import ConsoleEmailBackend, get_email_backend  # noqa: E402
from scripts.import_checklist import load_rows  # noqa: E402

TESTS_DIR = BACKEND_DIR / "data" / "tests"
RESULTS_DIR = BACKEND_DIR / "results"


class OtpInbox(logging.Handler):
    """Collects the one-time codes the console email backend writes to the log."""

    def __init__(self) -> None:
        super().__init__(logging.WARNING)
        self.codes: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        message = record.getMessage()
        if "[console email]" in message:
            # Emails show the code as two groups ("482 913").
            self.codes.append("".join(re.search(r"\b(\d{3}) ?(\d{3})\b", message).groups()))

    def attach(self) -> "OtpInbox":
        """Listen to the email backend's log and keep the codes off the console."""
        log = logging.getLogger("app.services.email_sender")
        log.addHandler(self)
        log.propagate = False
        return self


def temporary_database(folder: Path) -> sessionmaker:
    engine = create_engine(f"sqlite:///{(folder / 'test.db').as_posix()}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with factory() as db:  # the real checklist, as `python -m scripts.import_checklist` loads it
        db.add_all(Requirement(**row) for row in load_rows())
        db.commit()
    return factory


def start_server(factory: sessionmaker, upload_dir: Path, port: int) -> uvicorn.Server:
    def override_get_db():
        db = factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_session_factory] = lambda: factory
    app.dependency_overrides[get_email_backend] = ConsoleEmailBackend
    storage.UPLOAD_DIR = upload_dir

    # lifespan="off": the app's start-up opens adrej.db, which these tests must not touch.
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, lifespan="off", log_level="error"))
    threading.Thread(target=server.run, daemon=True).start()
    deadline = time.time() + 15
    while not server.started:
        if time.time() > deadline:
            sys.exit(f"The server did not start on port {port}.")
        time.sleep(0.05)
    return server


def stop_server(server: uvicorn.Server, factory: sessionmaker | None = None) -> None:
    """Stop the server, then close the temporary database's connections.

    On Windows a file that is still open cannot be deleted, so without dispose() the temporary folder's
    clean-up fails on test.db ("being used by another process") and the script stops before saving its results.
    """
    server.should_exit = True
    time.sleep(0.5)
    app.dependency_overrides.clear()
    if factory is not None:
        factory.kw["bind"].dispose()


def accept_policy(client, language="ar"):
    """Accept the current policy for the signed-in client (an httpx.Client with its bearer token).

    Reads current_policy_version from GET /auth/me and sends it back to POST /auth/accept-policy, as the frontend
    does; returns that response (200 with the account, policy_accepted true). Call it once per account, before its
    first PUT /profile, upload or POST /assessments. Consent belongs to the user, so later sign-ins need no new call.
    `language` is the interface language the policy was shown in ("ar" or "en"), recorded with the acceptance.
    """
    version = client.get("/auth/me").json()["user"]["current_policy_version"]
    return client.post("/auth/accept-policy", json={"policy_version": version, "language": language})


# ---------------------------------------------------------------- data


def load_company(name: str) -> tuple[dict, list[tuple[str, Path]]]:
    """The company's profile answers and its PDFs with their document types."""
    folder = TESTS_DIR / name
    if not (folder / "content.json").exists() or not (folder / "index.json").exists():
        sys.exit(f"data/tests/{name} has no content.json and index.json (a data room with document types).")
    content = json.loads((folder / "content.json").read_text(encoding="utf-8"))
    index = json.loads((folder / "index.json").read_text(encoding="utf-8"))
    files = [(entry["document_type"], folder / f"{entry['document']}.pdf") for entry in index]
    return content["company"], files


def profile_answers(company: dict, name: str) -> dict:
    """The profile questions. Answers the data set does not give are filled with neutral values: they decide
    only which CODE rows apply, not how long anything takes."""
    answers = {
        "legal_form": "LLC",
        "market": "Main",
        "has_employee_share_plan": False,
        "has_material_restructuring": False,
        "has_government_approvals": False,
    }
    answers.update(company.get("profile") or {})
    if answers["has_material_restructuring"] and "material_restructuring_completed_on" not in answers:
        if name != "holdout3":
            sys.exit(f"{name}: the profile says a material restructuring happened but gives no completion date.")
        # Rimaal (holdout3): the 2024 acquisition completed on 01/07/2024 (its financial statements, note 6).
        answers["material_restructuring_completed_on"] = "2024-07-01"
    return answers


def page_count(data: bytes) -> int:
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        return doc.page_count


class CountingClient:
    """Wraps the OpenAI client and records the tokens and cost of every responses.create call, so the cost
    covers the evaluation, the re-check and the Arabic note translation, not only the first call."""

    def __init__(self, client, log: list[dict]) -> None:
        self._client = client
        self._log = log
        self.responses = self

    def create(self, **kwargs):
        response = self._client.responses.create(**kwargs)
        usage = response.usage
        cached = getattr(getattr(usage, "input_tokens_details", None), "cached_tokens", 0) or 0
        self._log.append({
            "model": kwargs.get("model"),
            "input_tokens": usage.input_tokens,
            "cached_tokens": cached,
            "output_tokens": usage.output_tokens,
            "cost_usd": estimate_cost(kwargs.get("model"), usage.input_tokens, cached, usage.output_tokens),
        })
        return response

    def __getattr__(self, name):
        return getattr(self._client, name)
