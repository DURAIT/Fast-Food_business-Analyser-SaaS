"""Create and check hashed, single-use 6-digit email codes."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import AuthOtp, User, utcnow

OTP_TTL_MINUTES = 12
MAX_ATTEMPTS = 5
RESEND_COOLDOWN_SECONDS = 60
MAX_ISSUES_PER_WINDOW = 5
ISSUE_WINDOW_MINUTES = 15


def aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def generate_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def generate_challenge_token() -> str:
    return secrets.token_urlsafe(32)


def hash_code(code: str) -> str:
    salt = secrets.token_hex(16)
    digest = _digest(salt, code)
    return f"{salt}${digest}"


def verify_code(code: str, stored: str) -> bool:
    try:
        salt, digest = stored.split("$", 1)
    except ValueError:
        return False
    return hmac.compare_digest(_digest(salt, code), digest)


def hash_challenge_token(token: str) -> str:
    secret = get_settings().jwt_secret.encode("utf-8")
    return hmac.new(secret, token.encode("utf-8"), hashlib.sha256).hexdigest()


def _digest(salt: str, code: str) -> str:
    secret = get_settings().jwt_secret.encode("utf-8")
    return hmac.new(secret, f"{salt}:{code}".encode("utf-8"), hashlib.sha256).hexdigest()


def latest_open_otp(db: Session, user_id: int, purpose: str) -> AuthOtp | None:
    return (
        db.query(AuthOtp)
        .filter(
            AuthOtp.user_id == user_id,
            AuthOtp.purpose == purpose,
            AuthOtp.used_at.is_(None),
        )
        .order_by(AuthOtp.id.desc())
        .first()
    )


def find_by_challenge(db: Session, token: str, purpose: str) -> AuthOtp | None:
    token_hash = hash_challenge_token(token)
    return (
        db.query(AuthOtp)
        .filter(
            AuthOtp.challenge_token_hash == token_hash,
            AuthOtp.purpose == purpose,
            AuthOtp.used_at.is_(None),
        )
        .order_by(AuthOtp.id.desc())
        .first()
    )


def issue_otp(
    db: Session,
    user: User,
    purpose: str,
    destination_email: str,
    *,
    pending_email: str | None = None,
    with_challenge: bool = False,
) -> tuple[AuthOtp, str, str | None]:
    now = utcnow()
    recent = (
        db.query(AuthOtp)
        .filter(
            AuthOtp.user_id == user.id,
            AuthOtp.purpose == purpose,
            AuthOtp.created_at >= now - timedelta(minutes=ISSUE_WINDOW_MINUTES),
        )
        .count()
    )
    if recent >= MAX_ISSUES_PER_WINDOW:
        raise OtpRateLimited("Too many codes requested. Wait a few minutes and try again.")

    open_otp = latest_open_otp(db, user.id, purpose)
    if open_otp is not None:
        elapsed = (now - aware(open_otp.created_at)).total_seconds()
        if elapsed < RESEND_COOLDOWN_SECONDS and aware(open_otp.expires_at) > now:
            wait = max(1, int(RESEND_COOLDOWN_SECONDS - elapsed))
            raise OtpCooldown(wait)

    db.query(AuthOtp).filter(
        AuthOtp.user_id == user.id,
        AuthOtp.purpose == purpose,
        AuthOtp.used_at.is_(None),
    ).update({"used_at": now}, synchronize_session=False)

    code = generate_code()
    challenge = generate_challenge_token() if with_challenge else None
    row = AuthOtp(
        user_id=user.id,
        purpose=purpose,
        destination_email=destination_email,
        code_hash=hash_code(code),
        challenge_token_hash=hash_challenge_token(challenge) if challenge else None,
        pending_email=pending_email,
        expires_at=now + timedelta(minutes=OTP_TTL_MINUTES),
        attempts=0,
        created_at=now,
    )
    db.add(row)
    db.flush()
    return row, code, challenge


def consume_otp(db: Session, row: AuthOtp, code: str) -> None:
    now = utcnow()
    if row.used_at is not None:
        raise OtpInvalid("That code is no longer valid. Request a new one.")
    if aware(row.expires_at) <= now:
        row.used_at = now
        db.flush()
        raise OtpInvalid("That code has expired. Request a new one.")
    if row.attempts >= MAX_ATTEMPTS:
        row.used_at = now
        db.flush()
        raise OtpInvalid("Too many attempts. Request a new code.")
    if not verify_code(code.strip(), row.code_hash):
        row.attempts += 1
        if row.attempts >= MAX_ATTEMPTS:
            row.used_at = now
        db.flush()
        remaining = max(0, MAX_ATTEMPTS - row.attempts)
        if remaining == 0:
            raise OtpInvalid("Too many attempts. Request a new code.")
        raise OtpInvalid("That code is not correct.")
    row.used_at = now
    db.flush()


class OtpError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class OtpInvalid(OtpError):
    pass


class OtpCooldown(OtpError):
    def __init__(self, wait_seconds: int):
        super().__init__(f"Wait {wait_seconds} seconds before requesting another code.", 429)
        self.wait_seconds = wait_seconds


class OtpRateLimited(OtpError):
    def __init__(self, message: str):
        super().__init__(message, 429)
