from datetime import timedelta
from unittest.mock import MagicMock, patch

from app.models import AuthOtp, User, utcnow
from tests.conftest import auth, register


def _otp_rows(purpose: str | None = None) -> list[AuthOtp]:
    from app.database import SessionLocal

    assert SessionLocal is not None
    db = SessionLocal()
    try:
        query = db.query(AuthOtp)
        if purpose:
            query = query.filter(AuthOtp.purpose == purpose)
        return query.all()
    finally:
        db.close()


def _expire_open_otps(purpose: str) -> None:
    from app.database import SessionLocal

    assert SessionLocal is not None
    db = SessionLocal()
    try:
        for row in db.query(AuthOtp).filter(AuthOtp.purpose == purpose, AuthOtp.used_at.is_(None)):
            row.expires_at = utcnow() - timedelta(minutes=1)
        db.commit()
    finally:
        db.close()


def _clear_otp_cooldown(purpose: str) -> None:
    from app.database import SessionLocal

    assert SessionLocal is not None
    db = SessionLocal()
    try:
        for row in db.query(AuthOtp).filter(AuthOtp.purpose == purpose):
            row.created_at = utcnow() - timedelta(minutes=2)
        db.commit()
    finally:
        db.close()


def test_change_password_success_and_wrong_current(client):
    created = register(client, "owner@shop-a.test", "Shop A")
    headers = auth(created["access_token"])

    wrong = client.post(
        "/api/auth/password/change",
        headers=headers,
        json={
            "current_password": "not-the-password",
            "new_password": "new-password",
            "confirm_password": "new-password",
        },
    )
    assert wrong.status_code == 400
    still_old = client.post("/api/auth/login", json={"email": "owner@shop-a.test", "password": "password123"})
    assert still_old.status_code == 200

    changed = client.post(
        "/api/auth/password/change",
        headers=headers,
        json={
            "current_password": "password123",
            "new_password": "new-password",
            "confirm_password": "new-password",
        },
    )
    assert changed.status_code == 200, changed.text
    old_login = client.post("/api/auth/login", json={"email": "owner@shop-a.test", "password": "password123"})
    assert old_login.status_code == 401
    new_login = client.post("/api/auth/login", json={"email": "owner@shop-a.test", "password": "new-password"})
    assert new_login.status_code == 200


def test_forgot_and_reset_password_valid_invalid_expired_reused(client):
    register(client, "owner@shop-a.test", "Shop A")

    unknown = client.post("/api/auth/password/forgot", json={"email": "missing@shop-a.test"})
    known = client.post("/api/auth/password/forgot", json={"email": "owner@shop-a.test"})
    assert unknown.status_code == 200
    assert known.status_code == 200
    assert unknown.json()["message"] == known.json()["message"]
    assert "dev_otp" not in unknown.json()
    code = known.json()["dev_otp"]
    assert code and len(code) == 6

    stored = _otp_rows("password_reset")
    assert stored
    assert all(code not in row.code_hash for row in stored)
    assert all("$" in row.code_hash for row in stored)

    bad = client.post(
        "/api/auth/password/reset",
        json={
            "email": "owner@shop-a.test",
            "code": "000000",
            "new_password": "reset-pass-1",
            "confirm_password": "reset-pass-1",
        },
    )
    assert bad.status_code == 400

    reset = client.post(
        "/api/auth/password/reset",
        json={
            "email": "owner@shop-a.test",
            "code": code,
            "new_password": "reset-pass-1",
            "confirm_password": "reset-pass-1",
        },
    )
    assert reset.status_code == 200, reset.text
    logged = client.post("/api/auth/login", json={"email": "owner@shop-a.test", "password": "reset-pass-1"})
    assert logged.status_code == 200

    reused = client.post(
        "/api/auth/password/reset",
        json={
            "email": "owner@shop-a.test",
            "code": code,
            "new_password": "reset-pass-2",
            "confirm_password": "reset-pass-2",
        },
    )
    assert reused.status_code == 400

    _clear_otp_cooldown("password_reset")
    again = client.post("/api/auth/password/forgot", json={"email": "owner@shop-a.test"})
    expired_code = again.json()["dev_otp"]
    _expire_open_otps("password_reset")
    expired = client.post(
        "/api/auth/password/reset",
        json={
            "email": "owner@shop-a.test",
            "code": expired_code,
            "new_password": "reset-pass-3",
            "confirm_password": "reset-pass-3",
        },
    )
    assert expired.status_code == 400
    assert "expired" in expired.json()["detail"].lower()


def test_forgot_password_without_smtp_is_safe(client, monkeypatch):
    monkeypatch.setenv("AUTH_DEV_EXPOSE_OTP", "false")
    from app.config import get_settings

    get_settings.cache_clear()
    register(client, "owner@shop-a.test", "Shop A")
    response = client.post("/api/auth/password/forgot", json={"email": "owner@shop-a.test"})
    assert response.status_code == 503
    assert "SMTP" in response.json()["detail"]
    login = client.post("/api/auth/login", json={"email": "owner@shop-a.test", "password": "password123"})
    assert login.status_code == 200


def test_two_factor_setup_enable_disable_and_login(client):
    created = register(client, "owner@gmail.com", "Gmail Shop")
    headers = auth(created["access_token"])
    assert created["user"]["two_factor_enabled"] is False

    enable = client.post("/api/auth/security/2fa/enable", headers=headers)
    assert enable.status_code == 200, enable.text
    setup_code = enable.json()["dev_otp"]
    confirm = client.post(
        "/api/auth/security/2fa/enable/confirm",
        headers=headers,
        json={"code": setup_code},
    )
    assert confirm.status_code == 200, confirm.text
    assert confirm.json()["two_factor_enabled"] is True

    challenged = client.post("/api/auth/login", json={"email": "owner@gmail.com", "password": "password123"})
    assert challenged.status_code == 200, challenged.text
    body = challenged.json()
    assert body["requires_2fa"] is True
    assert "access_token" not in body
    assert body["destination_masked"].endswith("@gmail.com")
    assert body["destination_masked"].startswith("o***@")

    failed = client.post(
        "/api/auth/login/2fa",
        json={"challenge_token": body["challenge_token"], "code": "111111"},
    )
    assert failed.status_code == 400

    verified = client.post(
        "/api/auth/login/2fa",
        json={"challenge_token": body["challenge_token"], "code": body["dev_otp"]},
    )
    assert verified.status_code == 200, verified.text
    token = verified.json()["access_token"]
    me = client.get("/api/auth/me", headers=auth(token))
    assert me.status_code == 200
    assert me.json()["two_factor_enabled"] is True

    reused = client.post(
        "/api/auth/login/2fa",
        json={"challenge_token": body["challenge_token"], "code": body["dev_otp"]},
    )
    assert reused.status_code == 400

    disabled = client.post(
        "/api/auth/security/2fa/disable",
        headers=auth(token),
        json={"current_password": "password123"},
    )
    assert disabled.status_code == 200, disabled.text
    assert disabled.json()["two_factor_enabled"] is False
    plain = client.post("/api/auth/login", json={"email": "owner@gmail.com", "password": "password123"})
    assert plain.status_code == 200
    assert "access_token" in plain.json()


def test_two_factor_resend_and_max_attempts(client):
    created = register(client, "owner@gmail.com", "Gmail Shop")
    headers = auth(created["access_token"])
    setup = client.post("/api/auth/security/2fa/enable", headers=headers).json()["dev_otp"]
    client.post("/api/auth/security/2fa/enable/confirm", headers=headers, json={"code": setup})

    challenged = client.post("/api/auth/login", json={"email": "owner@gmail.com", "password": "password123"}).json()
    too_soon = client.post(
        "/api/auth/login/2fa/resend",
        json={"challenge_token": challenged["challenge_token"]},
    )
    assert too_soon.status_code == 429

    _clear_otp_cooldown("two_factor_login")
    resent = client.post(
        "/api/auth/login/2fa/resend",
        json={"challenge_token": challenged["challenge_token"]},
    )
    assert resent.status_code == 200, resent.text
    next_challenge = resent.json()
    assert next_challenge["challenge_token"] != challenged["challenge_token"]

    stale = client.post(
        "/api/auth/login/2fa",
        json={"challenge_token": challenged["challenge_token"], "code": challenged["dev_otp"]},
    )
    assert stale.status_code == 400

    for _ in range(5):
        wrong = client.post(
            "/api/auth/login/2fa",
            json={"challenge_token": next_challenge["challenge_token"], "code": "000000"},
        )
        assert wrong.status_code == 400
    locked = client.post(
        "/api/auth/login/2fa",
        json={"challenge_token": next_challenge["challenge_token"], "code": next_challenge["dev_otp"]},
    )
    assert locked.status_code == 400


def test_recovery_gmail_required_for_non_gmail_login(client):
    created = register(client, "owner@shop-a.test", "Shop A")
    headers = auth(created["access_token"])
    blocked = client.post("/api/auth/security/2fa/enable", headers=headers)
    assert blocked.status_code == 400

    sent = client.post(
        "/api/auth/security/recovery-email",
        headers=headers,
        json={"recovery_email": "owner.shop@gmail.com"},
    )
    assert sent.status_code == 200, sent.text
    verified = client.post(
        "/api/auth/security/recovery-email/verify",
        headers=headers,
        json={"code": sent.json()["dev_otp"]},
    )
    assert verified.status_code == 200, verified.text
    assert verified.json()["recovery_email"] == "owner.shop@gmail.com"
    enable = client.post("/api/auth/security/2fa/enable", headers=headers)
    assert enable.status_code == 200, enable.text


def test_disable_two_factor_with_fresh_code(client):
    created = register(client, "owner@gmail.com", "Gmail Shop")
    headers = auth(created["access_token"])
    setup = client.post("/api/auth/security/2fa/enable", headers=headers).json()["dev_otp"]
    client.post("/api/auth/security/2fa/enable/confirm", headers=headers, json={"code": setup})

    wrong = client.post(
        "/api/auth/security/2fa/disable",
        headers=headers,
        json={"current_password": "nope-nope"},
    )
    assert wrong.status_code == 400

    sent = client.post("/api/auth/security/2fa/disable/code", headers=headers)
    assert sent.status_code == 200, sent.text
    disabled = client.post(
        "/api/auth/security/2fa/disable",
        headers=headers,
        json={"code": sent.json()["dev_otp"]},
    )
    assert disabled.status_code == 200
    assert disabled.json()["two_factor_enabled"] is False


def test_mocked_gmail_smtp_sends_otp_templates(client, monkeypatch):
    monkeypatch.setenv("AUTH_DEV_EXPOSE_OTP", "false")
    monkeypatch.setenv("SMTP_HOST", "smtp.gmail.com")
    monkeypatch.setenv("SMTP_PORT", "587")
    monkeypatch.setenv("SMTP_USER", "spicebooks@gmail.com")
    monkeypatch.setenv("SMTP_PASSWORD", "app-password-value")
    monkeypatch.setenv("SMTP_FROM", "SpiceBooks <spicebooks@gmail.com>")
    monkeypatch.setenv("SMTP_USE_TLS", "true")
    from app.config import get_settings

    get_settings.cache_clear()

    smtp = MagicMock()
    smtp.__enter__.return_value = smtp
    smtp.__exit__.return_value = False
    sent_messages = []

    def capture(message):
        sent_messages.append(message)

    smtp.send_message.side_effect = capture

    register(client, "owner@gmail.com", "Gmail Shop")
    with patch("app.services.email.smtplib.SMTP", return_value=smtp) as smtp_cls:
        forgot = client.post("/api/auth/password/forgot", json={"email": "owner@gmail.com"})
        assert forgot.status_code == 200, forgot.text
        assert "dev_otp" not in forgot.json()
        smtp_cls.assert_called()
        smtp.starttls.assert_called()
        smtp.login.assert_called_with("spicebooks@gmail.com", "app-password-value")

    assert sent_messages
    message = sent_messages[0]
    assert message["To"] == "owner@gmail.com"
    body = message.get_body(preferencelist=("plain",)).get_content()
    html = message.get_body(preferencelist=("html",)).get_content()
    assert "expires in 12 minutes" in body
    assert "SpiceBooks" in html
    digits = [part for part in body.split() if part.isdigit() and len(part) == 6]
    assert digits
    stored = _otp_rows("password_reset")
    assert stored
    assert digits[0] not in stored[-1].code_hash
    reset = client.post(
        "/api/auth/password/reset",
        json={
            "email": "owner@gmail.com",
            "code": digits[0],
            "new_password": "mailed-pass",
            "confirm_password": "mailed-pass",
        },
    )
    assert reset.status_code == 200, reset.text


def test_demo_seed_accounts_keep_two_factor_off(client):
    from app.database import SessionLocal
    from app.seed import seed_database

    assert SessionLocal is not None
    db = SessionLocal()
    try:
        seed_database(db)
        users = db.query(User).filter(User.email.in_(["owner@saltandpepper.example", "owner@coastalbites.example"])).all()
        assert len(users) == 2
        assert all(user.two_factor_enabled is False for user in users)
    finally:
        db.close()

    for email, password in (
        ("owner@saltandpepper.example", "SaltPepper123"),
        ("owner@coastalbites.example", "CoastalBites123"),
    ):
        logged = client.post("/api/auth/login", json={"email": email, "password": password})
        assert logged.status_code == 200, logged.text
        assert "access_token" in logged.json()
        assert logged.json().get("requires_2fa") is not True
