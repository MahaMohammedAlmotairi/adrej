"""Tests for GET /health (run from backend/: python -m pytest)."""

import pytest
from sqlalchemy.exc import OperationalError

from app.database import get_db
from app.main import app


class BrokenSession:
    """A database session whose every query fails with the given error."""

    def __init__(self, error: Exception):
        self.error = error

    def execute(self, *args):
        raise self.error


def test_health_reports_ok_when_the_database_answers(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_health_reports_unavailable_when_the_database_fails(client):
    # OperationalError is one of SQLAlchemy's errors (for example "database is locked").
    error = OperationalError("SELECT 1", {}, Exception("database is locked"))
    app.dependency_overrides[get_db] = lambda: BrokenSession(error)

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "unavailable"}


def test_health_does_not_hide_an_error_that_is_not_from_the_database(client):
    # A bug in the code is not a database problem: it must not be reported as "unavailable".
    app.dependency_overrides[get_db] = lambda: BrokenSession(TypeError("a bug in the code"))

    with pytest.raises(TypeError):
        client.get("/health")
