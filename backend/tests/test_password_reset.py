from datetime import timedelta

from app.auth_models import OtpChallenge, PasswordResetToken, User
from app.models import utc_now

EMAIL = "sara@example.com"
PASSWORD = "original-password"
NEW_PASSWORD = "brand-new-password"


def error_code(response) -> str:
    return response.json()["detail"]["code"]


def wrong_code(code: str) -> str:
    return "000000" if code != "000000" else "111111"


def register(client, email=EMAIL, password=PASSWORD):
    response = client.post("/auth/register", json={"email": email, "password": password, "company_name": "شركة"})
    assert response.status_code == 201, response.text
    return response.json()


def signed_up(client, inbox):
    """Registered and verified; returns the session token."""
    challenge = register(client)
    return client.post(
        "/auth/verify-otp", json={"challenge_id": challenge["challenge_id"], "code": inbox.last_code()}
    ).json()["token"]


def forgot(client, email=EMAIL):
    return client.post("/auth/forgot-password", json={"email": email})


def verify_reset(client, challenge_id, code):
    return client.post("/auth/reset-password/verify", json={"challenge_id": challenge_id, "code": code})


def reset(client, reset_token, new_password=NEW_PASSWORD):
    return client.post("/auth/reset-password", json={"reset_token": reset_token, "new_password": new_password})


def login(client, password, email=EMAIL):
    return client.post("/auth/login", json={"email": email, "password": password})


def me(client, token):
    return client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})


def reset_token_for(client, inbox, email=EMAIL):
    challenge = forgot(client, email).json()
    return verify_reset(client, challenge["challenge_id"], inbox.last_code()).json()["reset_token"]


def test_full_reset_flow_signs_the_user_in(client, inbox):
    signed_up(client, inbox)

    response = forgot(client)
    assert response.status_code == 200
    challenge = response.json()
    assert challenge["purpose"] == "reset"
    assert challenge["masked_email"] == "s***@example.com"
    assert "إعادة تعيين كلمة المرور - Adrej" in inbox.messages()[-1]
    assert "كلمة مرورك الحالية لم تتغير" in inbox.messages()[-1]

    verified = verify_reset(client, challenge["challenge_id"], inbox.last_code())
    assert verified.status_code == 200
    assert set(verified.json()) == {"reset_token", "expires_at"}  # no session yet

    session = reset(client, verified.json()["reset_token"])
    assert session.status_code == 200
    assert me(client, session.json()["token"]).status_code == 200


def test_old_password_stops_working_and_new_one_works(client, inbox):
    signed_up(client, inbox)
    reset(client, reset_token_for(client, inbox))

    assert error_code(login(client, PASSWORD)) == "invalid_credentials"
    assert login(client, NEW_PASSWORD).status_code == 200


def test_reset_revokes_all_existing_sessions(client, inbox):
    old_token = signed_up(client, inbox)
    assert me(client, old_token).status_code == 200

    new_token = reset(client, reset_token_for(client, inbox)).json()["token"]

    assert me(client, old_token).status_code == 401
    assert me(client, new_token).status_code == 200


def test_reset_token_is_single_use(client, inbox):
    signed_up(client, inbox)
    token = reset_token_for(client, inbox)
    assert reset(client, token).status_code == 200

    reused = reset(client, token, new_password="another-password")

    assert reused.status_code == 400
    assert error_code(reused) == "invalid_reset_token"


def test_reset_token_expires(client, inbox, db_factory):
    signed_up(client, inbox)
    token = reset_token_for(client, inbox)
    with db_factory() as db:
        db.query(PasswordResetToken).update({PasswordResetToken.expires_at: utc_now() - timedelta(seconds=1)})
        db.commit()

    assert error_code(reset(client, token)) == "invalid_reset_token"


def test_unknown_reset_token_is_rejected(client):
    assert error_code(reset(client, "made-up-token")) == "invalid_reset_token"


def test_verify_otp_rejects_reset_challenges(client, inbox):
    signed_up(client, inbox)
    challenge = forgot(client).json()
    code = inbox.last_code()

    response = client.post("/auth/verify-otp", json={"challenge_id": challenge["challenge_id"], "code": code})

    assert response.status_code == 404
    assert error_code(response) == "invalid_challenge"
    # The refused attempt neither consumed nor spent the code.
    assert verify_reset(client, challenge["challenge_id"], code).status_code == 200


def test_reset_verify_rejects_login_challenges(client, inbox):
    signed_up(client, inbox)
    challenge = login(client, PASSWORD).json()

    response = verify_reset(client, challenge["challenge_id"], inbox.last_code())

    assert error_code(response) == "invalid_challenge"


def test_wrong_reset_code_counts_down_then_locks(client, inbox):
    signed_up(client, inbox)
    challenge = forgot(client).json()
    code = inbox.last_code()

    for expected_remaining in (4, 3, 2, 1):
        response = verify_reset(client, challenge["challenge_id"], wrong_code(code))
        assert error_code(response) == "invalid_code"
        assert response.json()["detail"]["remaining_attempts"] == expected_remaining

    assert error_code(verify_reset(client, challenge["challenge_id"], wrong_code(code))) == "too_many_attempts"
    assert error_code(verify_reset(client, challenge["challenge_id"], code)) == "too_many_attempts"


def test_unknown_email_looks_the_same_but_sends_nothing(client, inbox, db_factory):
    signed_up(client, inbox)
    sent_before = len(inbox.messages())

    known = forgot(client).json()
    unknown_response = forgot(client, "nobody@example.com")

    assert unknown_response.status_code == 200
    unknown = unknown_response.json()
    assert set(unknown) == set(known)
    assert unknown["purpose"] == "reset"
    assert unknown["masked_email"] == "n***@example.com"
    assert len(inbox.messages()) == sent_before + 1  # only the known email got a message
    with db_factory() as db:
        assert db.get(OtpChallenge, unknown["challenge_id"]) is None
    # The decoy challenge can't be used.
    assert error_code(verify_reset(client, unknown["challenge_id"], "123456")) == "invalid_challenge"


def test_resend_works_for_reset_challenges(client, inbox, db_factory):
    signed_up(client, inbox)
    challenge = forgot(client).json()
    with db_factory() as db:
        db.get(OtpChallenge, challenge["challenge_id"]).last_sent_at = utc_now() - timedelta(seconds=61)
        db.commit()

    response = client.post("/auth/resend-otp", json={"challenge_id": challenge["challenge_id"]})

    assert response.status_code == 200
    assert "إعادة تعيين كلمة المرور - Adrej" in inbox.messages()[-1]
    assert verify_reset(client, challenge["challenge_id"], inbox.last_code()).status_code == 200


def test_repeated_requests_within_cooldown_reuse_the_challenge(client, inbox):
    signed_up(client, inbox)
    sent_before = len(inbox.messages())

    first = forgot(client).json()
    second = forgot(client).json()

    assert first["challenge_id"] == second["challenge_id"]
    assert len(inbox.messages()) == sent_before + 1


def test_reset_activates_a_never_verified_account(client, inbox, db_factory):
    register(client)  # code never entered

    session = reset(client, reset_token_for(client, inbox))

    assert session.status_code == 200
    assert session.json()["user"]["is_active"] is True
    with db_factory() as db:
        assert db.query(User).one().verified_at is not None


def test_new_password_follows_register_rules(client, inbox):
    signed_up(client, inbox)
    token = reset_token_for(client, inbox)

    assert reset(client, token, new_password="short").status_code == 422
    # Not trimmed: surrounding spaces are part of the password.
    assert reset(client, token, new_password="  spaced pw  ").status_code == 200
    assert error_code(login(client, "spaced pw")) == "invalid_credentials"
    assert login(client, "  spaced pw  ").status_code == 200
