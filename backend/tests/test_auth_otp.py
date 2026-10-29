from datetime import timedelta

from sqlalchemy import func, select

from app.auth_models import AuthSession, OtpChallenge, User
from app.models import Company, utc_now
from app.services.email_sender import EmailSendError, get_email_backend
from app.main import app

EMAIL = "sara@example.com"
PASSWORD = "correct-horse-battery"
COMPANY = "شركة الأفق"


def error_code(response) -> str:
    return response.json()["detail"]["code"]


def wrong_code(code: str) -> str:
    return "000000" if code != "000000" else "111111"


def register(client, email=EMAIL, password=PASSWORD, company_name=COMPANY):
    response = client.post("/auth/register", json={"email": email, "password": password, "company_name": company_name})
    assert response.status_code == 201, response.text
    return response.json()


def verify(client, challenge_id, code):
    return client.post("/auth/verify-otp", json={"challenge_id": challenge_id, "code": code})


def resend(client, challenge_id):
    return client.post("/auth/resend-otp", json={"challenge_id": challenge_id})


def shift_challenge(db_factory, challenge_id, **changes):
    """Move a challenge's timestamps instead of waiting in real time."""
    with db_factory() as db:
        challenge = db.get(OtpChallenge, challenge_id)
        for field, value in changes.items():
            setattr(challenge, field, value)
        db.commit()


def registered_and_verified(client, inbox):
    challenge = register(client)
    return verify(client, challenge["challenge_id"], inbox.last_code()).json()


# --- The flows from the spec ---------------------------------------------------------


def test_correct_code_activates_account_and_returns_session(client, inbox):
    challenge = register(client)
    assert challenge["masked_email"] == "s***@example.com"
    assert challenge["purpose"] == "register"
    assert "token" not in challenge

    response = verify(client, challenge["challenge_id"], inbox.last_code())

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["user"]["email"] == EMAIL
    assert body["user"]["is_active"] is True
    assert body["company"]["name"] == COMPANY
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {body['token']}"})
    assert me.status_code == 200
    assert me.json()["company"]["name"] == COMPANY


def test_wrong_code_counts_down_remaining_attempts(client, inbox):
    challenge = register(client)
    code = inbox.last_code()

    for expected_remaining in (4, 3, 2, 1):
        response = verify(client, challenge["challenge_id"], wrong_code(code))
        assert response.status_code == 400
        assert error_code(response) == "invalid_code"
        assert response.json()["detail"]["remaining_attempts"] == expected_remaining

    assert verify(client, challenge["challenge_id"], code).status_code == 200


def test_fifth_wrong_code_locks_the_challenge(client, inbox):
    challenge = register(client)
    code = inbox.last_code()
    for _ in range(4):
        verify(client, challenge["challenge_id"], wrong_code(code))

    fifth = verify(client, challenge["challenge_id"], wrong_code(code))
    assert fifth.status_code == 429
    assert error_code(fifth) == "too_many_attempts"

    # Locked: even the right code and a resend are refused; the user must log in again.
    assert error_code(verify(client, challenge["challenge_id"], code)) == "too_many_attempts"
    assert error_code(resend(client, challenge["challenge_id"])) == "too_many_attempts"


def test_expired_code_is_rejected(client, inbox, db_factory):
    challenge = register(client)
    shift_challenge(db_factory, challenge["challenge_id"], expires_at=utc_now() - timedelta(seconds=1))

    response = verify(client, challenge["challenge_id"], inbox.last_code())

    assert response.status_code == 410
    assert error_code(response) == "expired"


def test_resend_has_a_cooldown(client, inbox, db_factory):
    challenge = register(client)

    too_soon = resend(client, challenge["challenge_id"])
    assert too_soon.status_code == 429
    assert error_code(too_soon) == "resend_too_soon"
    assert "resend_available_at" in too_soon.json()["detail"]

    shift_challenge(db_factory, challenge["challenge_id"], last_sent_at=utc_now() - timedelta(seconds=61))
    allowed = resend(client, challenge["challenge_id"])
    assert allowed.status_code == 200
    assert set(allowed.json()) == {"resend_available_at", "expires_at"}
    assert len(inbox.codes()) == 2


def test_old_code_stops_working_after_resend(client, inbox, db_factory):
    challenge = register(client)
    old_code = inbox.last_code()
    shift_challenge(db_factory, challenge["challenge_id"], last_sent_at=utc_now() - timedelta(seconds=61))
    resend(client, challenge["challenge_id"])
    new_code = inbox.last_code()

    if old_code != new_code:  # 1-in-a-million chance the new code repeats
        old = verify(client, challenge["challenge_id"], old_code)
        assert error_code(old) == "invalid_code"
    assert verify(client, challenge["challenge_id"], new_code).status_code == 200


def test_used_code_cannot_be_reused(client, inbox):
    challenge = register(client)
    code = inbox.last_code()
    assert verify(client, challenge["challenge_id"], code).status_code == 200

    reused = verify(client, challenge["challenge_id"], code)

    assert reused.status_code == 404
    assert error_code(reused) == "invalid_challenge"


# --- Additional rules ----------------------------------------------------------------


def test_resend_limit_is_five_sends_per_challenge(client, inbox, db_factory):
    challenge = register(client)  # send 1
    for _ in range(4):  # sends 2-5
        shift_challenge(db_factory, challenge["challenge_id"], last_sent_at=utc_now() - timedelta(seconds=61))
        assert resend(client, challenge["challenge_id"]).status_code == 200

    shift_challenge(db_factory, challenge["challenge_id"], last_sent_at=utc_now() - timedelta(seconds=61))
    sixth = resend(client, challenge["challenge_id"])

    assert sixth.status_code == 429
    assert error_code(sixth) == "resend_limit_reached"


def test_login_sends_code_and_returns_no_session(client, inbox):
    registered_and_verified(client, inbox)

    response = client.post("/auth/login", json={"email": "  SARA@example.com ", "password": PASSWORD})

    assert response.status_code == 200
    body = response.json()
    assert body["purpose"] == "login"
    assert "token" not in body
    session = verify(client, body["challenge_id"], inbox.last_code())
    assert session.status_code == 200


def test_login_gives_same_error_for_unknown_email_and_wrong_password(client, inbox):
    registered_and_verified(client, inbox)

    wrong_password = client.post("/auth/login", json={"email": EMAIL, "password": "not-the-password"})
    unknown_email = client.post("/auth/login", json={"email": "nobody@example.com", "password": PASSWORD})

    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()
    assert error_code(wrong_password) == "invalid_credentials"


def test_login_on_unverified_account_sends_a_verification_code(client, inbox):
    register(client)

    response = client.post("/auth/login", json={"email": EMAIL, "password": PASSWORD})

    assert response.status_code == 200
    assert response.json()["purpose"] == "register"
    session = verify(client, response.json()["challenge_id"], inbox.last_code())
    assert session.json()["user"]["is_active"] is True


def test_register_rejects_an_already_verified_email(client, inbox):
    registered_and_verified(client, inbox)

    response = client.post("/auth/register", json={"email": EMAIL, "password": PASSWORD, "company_name": "x"})

    assert response.status_code == 409
    assert error_code(response) == "email_taken"


def test_new_login_replaces_the_previous_challenge(client, inbox):
    registered_and_verified(client, inbox)
    first = client.post("/auth/login", json={"email": EMAIL, "password": PASSWORD}).json()
    first_code = inbox.last_code()
    client.post("/auth/login", json={"email": EMAIL, "password": PASSWORD})

    assert error_code(verify(client, first["challenge_id"], first_code)) == "invalid_challenge"


def test_logout_revokes_the_token(client, inbox):
    token = registered_and_verified(client, inbox)["token"]
    headers = {"Authorization": f"Bearer {token}"}

    assert client.post("/auth/logout", headers=headers).status_code == 204
    assert client.get("/auth/me", headers=headers).status_code == 401


def test_me_requires_a_valid_token(client):
    assert error_code(client.get("/auth/me")) == "unauthorized"
    assert client.get("/auth/me", headers={"Authorization": "Bearer made-up"}).status_code == 401


def test_expired_session_is_rejected(client, inbox, db_factory):
    token = registered_and_verified(client, inbox)["token"]
    with db_factory() as db:
        db.query(AuthSession).update({AuthSession.expires_at: utc_now() - timedelta(seconds=1)})
        db.commit()

    assert client.get("/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_secrets_are_stored_only_as_hashes(client, inbox, db_factory):
    challenge = register(client)
    code = inbox.last_code()
    token = verify(client, challenge["challenge_id"], code).json()["token"]

    with db_factory() as db:
        user = db.scalar(select(User))
        stored_challenge = db.get(OtpChallenge, challenge["challenge_id"])
        stored_session = db.scalar(select(AuthSession))
    assert PASSWORD not in user.password_hash and user.password_hash.startswith("$argon2")
    assert code not in stored_challenge.code_hash
    assert stored_session.token_hash != token


def test_challenge_ids_are_random_and_unguessable(client):
    first = register(client, email="a@example.com")["challenge_id"]
    second = register(client, email="b@example.com")["challenge_id"]

    assert first != second
    assert len(first) >= 40
    assert not first.isdigit()


def test_failed_email_send_leaves_nothing_usable(client, db_factory):
    class FailingBackend:
        def send(self, to, subject, body):
            raise EmailSendError

    app.dependency_overrides[get_email_backend] = FailingBackend

    response = client.post("/auth/register", json={"email": EMAIL, "password": PASSWORD, "company_name": COMPANY})

    assert response.status_code == 502
    assert error_code(response) == "email_send_failed"
    with db_factory() as db:
        assert db.scalar(select(func.count()).select_from(OtpChallenge)) == 0
        assert db.scalar(select(func.count()).select_from(User)) == 0
        assert db.scalar(select(func.count()).select_from(Company)) == 0


def test_password_is_not_trimmed(client, inbox):
    challenge = register(client, password="  spaced password  ")
    verify(client, challenge["challenge_id"], inbox.last_code())

    trimmed = client.post("/auth/login", json={"email": EMAIL, "password": "spaced password"})
    exact = client.post("/auth/login", json={"email": EMAIL, "password": "  spaced password  "})

    assert trimmed.status_code == 401
    assert exact.status_code == 200
