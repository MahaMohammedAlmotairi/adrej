from datetime import timedelta

import pytest
from sqlalchemy import create_engine, text

from app import policy
from app.auth_models import PolicyAcceptance, User
from app.database import Base
from app.migrations import upgrade_companies_table
from app.models import Company
from app.schemas import today_in_riyadh
from app.services.auth import create_session, hash_password

COMPLETE = {
    "legal_form": "LLC",
    "market": "Main",
    "expected_market_value": 450_000_000,
    "public_ownership_percentage": 35,
    "has_employee_share_plan": False,
    "has_material_restructuring": False,
    "has_government_approvals": False,
}


@pytest.fixture
def auth(db_factory):
    """Headers for a signed-in user whose company has only a name (as after registration)."""
    with db_factory() as db:
        company = Company(name="شركة الأفق")
        db.add(company)
        db.flush()
        user = User(email="sara@example.com", password_hash=hash_password("x" * 8), company_id=company.id, is_active=True)
        db.add(user)
        # Shared helper: the user has accepted the current policy (tests/test_policy_consent.py covers the rest).
        db.add(PolicyAcceptance(user=user, policy_version=policy.CURRENT_POLICY_VERSION))
        db.flush()
        token, _ = create_session(db, user)
        db.commit()
    return {"Authorization": f"Bearer {token}"}


def put(client, auth, **fields):
    return client.put("/profile", json=fields, headers=auth)


def error_types(response) -> dict[str, str]:
    assert response.status_code == 422, response.text
    return {issue["loc"][-1]: issue["type"] for issue in response.json()["detail"]}


def test_profile_requires_a_session(client):
    assert client.get("/profile").status_code == 401
    assert client.put("/profile", json=COMPLETE).status_code == 401


def test_new_profile_is_incomplete_and_lists_missing_fields(client, auth):
    body = client.get("/profile", headers=auth).json()

    assert body["profile_complete"] is False
    assert body["missing_fields"] == ["legal_form", "market", "has_employee_share_plan", "has_material_restructuring", "has_government_approvals"]
    assert body["legal_form"] is None and body["has_employee_share_plan"] is None


def test_complete_profile_without_optional_fields(client, auth):
    fields = {k: v for k, v in COMPLETE.items() if k not in ("expected_market_value", "public_ownership_percentage")}
    body = put(client, auth, **fields).json()

    assert body["profile_complete"] is True
    assert body["missing_fields"] == []


def test_completeness_is_also_returned_by_auth_me(client, auth):
    put(client, auth, **COMPLETE)
    company = client.get("/auth/me", headers=auth).json()["company"]

    assert company["profile_complete"] is True
    assert company["expected_market_value"] == 450_000_000
    assert company["public_ownership_percentage"] == 35.0


def test_partial_profile_can_be_saved(client, auth):
    response = put(client, auth, legal_form="JSC")

    assert response.status_code == 200
    assert response.json()["profile_complete"] is False
    assert "legal_form" not in response.json()["missing_fields"]


def test_false_counts_as_answered(client, auth):
    body = put(client, auth, legal_form="LLC", market="Main", has_employee_share_plan=False,
               has_material_restructuring=False, has_government_approvals=False).json()

    assert body["profile_complete"] is True


def test_put_replaces_all_answers(client, auth):
    put(client, auth, **COMPLETE)
    body = put(client, auth, legal_form="LLC").json()

    assert body["market"] is None
    assert body["expected_market_value"] is None
    assert body["profile_complete"] is False


@pytest.mark.parametrize("field, value", [("legal_form", "Partnership"), ("legal_form", "llc"), ("market", "Nomu")])
def test_enum_fields_reject_other_values(client, auth, field, value):
    assert field in error_types(put(client, auth, **{**COMPLETE, field: value}))


def test_market_cap_accepts_values_above_32_bits(client, auth):
    body = put(client, auth, **{**COMPLETE, "expected_market_value": 5_000_000_000}).json()

    assert body["expected_market_value"] == 5_000_000_000


@pytest.mark.parametrize("value", [-1, 2**63, 1.5, "abc"])
def test_market_cap_rejects_invalid_values(client, auth, value):
    assert "expected_market_value" in error_types(put(client, auth, **{**COMPLETE, "expected_market_value": value}))


@pytest.mark.parametrize("value, stored", [(0, 0.0), (100, 100.0), (35.5, 35.5), ("12.25", 12.25)])
def test_public_float_accepts_0_to_100_with_two_decimals(client, auth, value, stored):
    body = put(client, auth, **{**COMPLETE, "public_ownership_percentage": value}).json()

    assert body["public_ownership_percentage"] == stored


@pytest.mark.parametrize("value", [-0.01, 100.01, 35.555])
def test_public_float_rejects_out_of_range_or_too_precise(client, auth, value):
    assert "public_ownership_percentage" in error_types(put(client, auth, **{**COMPLETE, "public_ownership_percentage": value}))


def test_restructuring_date_is_required_when_restructuring_is_true(client, auth):
    errors = error_types(put(client, auth, **{**COMPLETE, "has_material_restructuring": True}))

    assert errors == {"material_restructuring_completed_on": "restructuring_date_required"}


def test_restructuring_date_cannot_be_in_the_future(client, auth):
    tomorrow = (today_in_riyadh() + timedelta(days=1)).isoformat()
    errors = error_types(
        put(client, auth, **{**COMPLETE, "has_material_restructuring": True, "material_restructuring_completed_on": tomorrow})
    )

    assert errors == {"material_restructuring_completed_on": "date_in_future"}


def test_restructuring_date_today_or_past_completes_the_profile(client, auth):
    for day in (today_in_riyadh(), today_in_riyadh() - timedelta(days=400)):
        body = put(
            client, auth, **{**COMPLETE, "has_material_restructuring": True, "material_restructuring_completed_on": day.isoformat()}
        ).json()
        assert body["material_restructuring_completed_on"] == day.isoformat()
        assert body["profile_complete"] is True


@pytest.mark.parametrize("answer", [False, None])
def test_restructuring_date_is_cleared_unless_restructuring_is_true(client, auth, answer):
    past = (today_in_riyadh() - timedelta(days=30)).isoformat()
    put(client, auth, **{**COMPLETE, "has_material_restructuring": True, "material_restructuring_completed_on": past})

    body = put(client, auth, **{**COMPLETE, "has_material_restructuring": answer, "material_restructuring_completed_on": past}).json()

    assert body["material_restructuring_completed_on"] is None


def test_missing_restructuring_date_makes_profile_incomplete():
    """Guards the rule itself, e.g. for rows written outside the API."""
    company = Company(name="X", legal_form="LLC", market="Main", has_employee_share_plan=True,
                      has_material_restructuring=True, has_government_approvals=False)

    assert company.missing_profile_fields == ["material_restructuring_completed_on"]
    assert company.profile_complete is False


def test_blank_name_is_missing():
    company = Company(name="  ", legal_form="LLC", market="Main", has_employee_share_plan=True,
                      has_material_restructuring=False, has_government_approvals=False)

    assert company.missing_profile_fields == ["name"]


def test_old_companies_table_is_upgraded_and_values_mapped(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'old.db'}")
    with engine.begin() as conn:
        conn.execute(text(
            "CREATE TABLE companies (id INTEGER PRIMARY KEY, name VARCHAR(255) NOT NULL, "
            "legal_form VARCHAR(50) NOT NULL, market VARCHAR(50) NOT NULL, created_at DATETIME NOT NULL)"
        ))
        conn.execute(text(
            "INSERT INTO companies VALUES "
            "(1, 'A', 'LLC', 'Main', '2026-01-01'), (2, 'B', ' joint stock company ', 'main market', '2026-01-01'), "
            "(3, 'C', 'Partnership', 'Nomu', '2026-01-01'), (4, 'D', 'شركة ذات مسؤولية محدودة', 'السوق الرئيسية', '2026-01-01')"
        ))

    upgrade_companies_table(engine)
    upgrade_companies_table(engine)  # second run is a no-op
    Base.metadata.create_all(engine)

    with engine.connect() as conn:
        rows = conn.execute(text("SELECT id, legal_form, market, has_material_restructuring FROM companies ORDER BY id")).all()
    assert rows == [(1, "LLC", "Main", None), (2, "JSC", "Main", None), (3, None, None, None), (4, "LLC", "Main", None)]
    engine.dispose()
