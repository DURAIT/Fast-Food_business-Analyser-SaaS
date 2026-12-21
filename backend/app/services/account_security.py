"""Password change, recovery, and Gmail email 2FA."""

from __future__ import annotations

import logging

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.auth import hash_password, verify_password
from app.config import get_settings
from app.models import User
from app.services.email import (
    EmailDeliveryError,
    is_gmail_address,
    mask_email,
    send_otp_email,
    smtp_configured,
)
from app.services.otp import (
    OTP_TTL_MINUTES,
    RESEND_COOLDOWN_SECONDS,
    OtpCooldown,
    OtpError,
    OtpInvalid,
    consume_otp,
    find_by_challenge,
    issue_otp,
    latest_open_otp,
)

logger = logging.getLogger("spicebooks.security")

GENERIC_RESET_MESSAGE = (
    "If an account exists for that email, we sent a 6-digit code. Check the Gmail inbox for this shop."
)


def security_payload(user: User) -> dict:
    destination = two_factor_destination(user)
    suggested = suggested_recovery_email(user)
    return {
        "email": user.email,
        "recovery_email": user.recovery_email or "",
        "recovery_email_verified": bool(user.recovery_email_verified),
        "suggested_recovery_email": suggested,
        "two_factor_enabled": bool(user.two_factor_enabled),
        "two_factor_destination_masked": mask_email(destination) if destination else "",
        "smtp_configured": smtp_configured() or get_settings().auth_dev_expose_otp,
    }


def suggested_recovery_email(user: User) -> str:
    if user.recovery_email:
        return user.recovery_email
    if is_gmail_address(user.email):
        return user.email.lower()
    return ""


def two_factor_destination(user: User) -> str | None:
    if user.recovery_email and user.recovery_email_verified and is_gmail_address(user.recovery_email):
        return user.recovery_email.lower()
    if is_gmail_address(user.email):
        return user.email.lower()
    return None


def recovery_destination(user: User) -> str:
    if user.recovery_email and user.recovery_email_verified:
        return user.recovery_email.lower()
    return user.email.lower()


def change_password(db: Session, user: User, current_password: str, new_password: str, confirm_password: str) -> None:
    _assert_new_password(new_password, confirm_password)
    if not verify_password(current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is not correct")
    if verify_password(new_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Choose a new password that is different from the current one")
    user.password_hash = hash_password(new_password)
    db.commit()


def request_password_reset(db: Session, email: str) -> dict:
    if not smtp_configured() and not get_settings().auth_dev_expose_otp:
        raise HTTPException(
            status_code=503,
            detail="Email delivery is not configured. Set Gmail SMTP in the server .env file.",
        )
    user = db.query(User).filter(User.email == email.lower()).one_or_none()
    payload = {"ok": True, "message": GENERIC_RESET_MESSAGE}
    if user is None:
        return payload
    destination = recovery_destination(user)
    try:
        _issue_and_send(db, user, "password_reset", destination)
    except OtpCooldown:
        # Same generic reply so a second tap does not reveal whether the account exists.
        return payload
    except OtpError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    except EmailDeliveryError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    db.commit()
    if get_settings().auth_dev_expose_otp:
        payload["dev_otp"] = _last_dev_otp(user.id, "password_reset")
    return payload


def reset_password(db: Session, email: str, code: str, new_password: str, confirm_password: str) -> None:
    _assert_new_password(new_password, confirm_password)
    user = db.query(User).filter(User.email == email.lower()).one_or_none()
    if user is None:
        raise HTTPException(status_code=400, detail="That code is not correct.")
    row = latest_open_otp(db, user.id, "password_reset")
    if row is None:
        raise HTTPException(status_code=400, detail="That code is not correct.")
    try:
        consume_otp(db, row, code)
    except OtpInvalid as exc:
        db.commit()
        raise HTTPException(status_code=400, detail=exc.message) from exc
    user.password_hash = hash_password(new_password)
    db.commit()


def start_two_factor_login(db: Session, user: User) -> dict:
    destination = two_factor_destination(user)
    if not destination:
        raise HTTPException(
            status_code=400,
            detail="Two-factor authentication is on, but this account has no verified Gmail address.",
        )
    try:
        _row, code, challenge = _issue_and_send(
            db, user, "two_factor_login", destination, with_challenge=True
        )
    except OtpError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    except EmailDeliveryError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    db.commit()
    payload = {
        "requires_2fa": True,
        "challenge_token": challenge,
        "destination_masked": mask_email(destination),
        "expires_in_seconds": OTP_TTL_MINUTES * 60,
        "resend_after_seconds": RESEND_COOLDOWN_SECONDS,
    }
    if get_settings().auth_dev_expose_otp:
        payload["dev_otp"] = code
    return payload


def verify_two_factor_login(db: Session, challenge_token: str, code: str) -> User:
    row = find_by_challenge(db, challenge_token, "two_factor_login")
    if row is None:
        raise HTTPException(status_code=400, detail="That sign-in step has expired. Enter your password again.")
    try:
        consume_otp(db, row, code)
    except OtpInvalid as exc:
        db.commit()
        raise HTTPException(status_code=400, detail=exc.message) from exc
    user = db.get(User, row.user_id)
    if user is None or not user.two_factor_enabled:
        db.commit()
        raise HTTPException(status_code=400, detail="That sign-in step has expired. Enter your password again.")
    db.commit()
    return user


def resend_two_factor_login(db: Session, challenge_token: str) -> dict:
    row = find_by_challenge(db, challenge_token, "two_factor_login")
    if row is None:
        raise HTTPException(status_code=400, detail="That sign-in step has expired. Enter your password again.")
    user = db.get(User, row.user_id)
    if user is None or not user.two_factor_enabled:
        raise HTTPException(status_code=400, detail="That sign-in step has expired. Enter your password again.")
    return start_two_factor_login(db, user)


def request_recovery_email(db: Session, user: User, recovery_email: str) -> dict:
    email = recovery_email.strip().lower()
    if not is_gmail_address(email):
        raise HTTPException(status_code=400, detail="Use a Gmail address such as name@gmail.com")
    try:
        _issue_and_send(db, user, "recovery_email", email, pending_email=email)
    except OtpError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    except EmailDeliveryError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    db.commit()
    return _otp_sent_payload("recovery_email", email, user.id)


def confirm_recovery_email(db: Session, user: User, code: str) -> dict:
    row = latest_open_otp(db, user.id, "recovery_email")
    if row is None or not row.pending_email:
        raise HTTPException(status_code=400, detail="Request a new Gmail verification code first.")
    try:
        consume_otp(db, row, code)
    except OtpInvalid as exc:
        db.commit()
        raise HTTPException(status_code=400, detail=exc.message) from exc
    user.recovery_email = row.pending_email
    user.recovery_email_verified = True
    db.commit()
    db.refresh(user)
    return security_payload(user)


def start_enable_two_factor(db: Session, user: User) -> dict:
    if user.two_factor_enabled:
        raise HTTPException(status_code=400, detail="Two-factor authentication is already on")
    destination = two_factor_destination(user)
    if not destination:
        raise HTTPException(
            status_code=400,
            detail="Add and verify a Gmail address before turning on two-factor authentication.",
        )
    try:
        _issue_and_send(db, user, "two_factor_setup", destination)
    except OtpError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    except EmailDeliveryError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    db.commit()
    return _otp_sent_payload("two_factor_setup", destination, user.id)


def confirm_enable_two_factor(db: Session, user: User, code: str) -> dict:
    row = latest_open_otp(db, user.id, "two_factor_setup")
    if row is None:
        raise HTTPException(status_code=400, detail="Request a new setup code first.")
    try:
        consume_otp(db, row, code)
    except OtpInvalid as exc:
        db.commit()
        raise HTTPException(status_code=400, detail=exc.message) from exc
    destination = two_factor_destination(user) or row.destination_email
    if is_gmail_address(user.email) and not user.recovery_email:
        user.recovery_email = user.email.lower()
        user.recovery_email_verified = True
    elif destination and not user.recovery_email_verified:
        user.recovery_email = destination
        user.recovery_email_verified = True
    user.two_factor_enabled = True
    db.commit()
    db.refresh(user)
    return security_payload(user)


def disable_two_factor(
    db: Session,
    user: User,
    current_password: str | None,
    code: str | None,
) -> dict:
    if not user.two_factor_enabled:
        raise HTTPException(status_code=400, detail="Two-factor authentication is already off")
    password_ok = bool(current_password) and verify_password(current_password or "", user.password_hash)
    if password_ok:
        user.two_factor_enabled = False
        db.commit()
        db.refresh(user)
        return security_payload(user)
    if code:
        row = latest_open_otp(db, user.id, "two_factor_disable")
        if row is None:
            raise HTTPException(status_code=400, detail="Request a new 2FA code, or enter your current password.")
        try:
            consume_otp(db, row, code)
        except OtpInvalid as exc:
            db.commit()
            raise HTTPException(status_code=400, detail=exc.message) from exc
        user.two_factor_enabled = False
        db.commit()
        db.refresh(user)
        return security_payload(user)
    if current_password:
        raise HTTPException(status_code=400, detail="Current password is not correct")
    raise HTTPException(status_code=400, detail="Confirm your current password or a fresh 2FA code.")


def start_disable_two_factor(db: Session, user: User) -> dict:
    if not user.two_factor_enabled:
        raise HTTPException(status_code=400, detail="Two-factor authentication is already off")
    destination = two_factor_destination(user)
    if not destination:
        raise HTTPException(status_code=400, detail="No verified Gmail address is available for a 2FA code.")
    try:
        _issue_and_send(db, user, "two_factor_disable", destination)
    except OtpError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    except EmailDeliveryError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    db.commit()
    return _otp_sent_payload("two_factor_disable", destination, user.id)


def _assert_new_password(new_password: str, confirm_password: str) -> None:
    if new_password != confirm_password:
        raise HTTPException(status_code=400, detail="New password and confirmation do not match")
    if len(new_password) < 8:
        raise HTTPException(status_code=400, detail="New password must be at least 8 characters")


def _issue_and_send(
    db: Session,
    user: User,
    purpose: str,
    destination: str,
    *,
    pending_email: str | None = None,
    with_challenge: bool = False,
):
    row, code, challenge = issue_otp(
        db,
        user,
        purpose,
        destination,
        pending_email=pending_email,
        with_challenge=with_challenge,
    )
    send_otp_email(destination, purpose, code, OTP_TTL_MINUTES)
    if get_settings().auth_dev_expose_otp:
        logger.warning("DEV OTP for user %s purpose %s: %s", user.id, purpose, code)
        _DEV_OTPS[(user.id, purpose)] = code
    return row, code, challenge


_DEV_OTPS: dict[tuple[int, str], str] = {}


def _last_dev_otp(user_id: int, purpose: str) -> str | None:
    return _DEV_OTPS.get((user_id, purpose))


def _otp_sent_payload(purpose: str, destination: str, user_id: int) -> dict:
    payload = {
        "ok": True,
        "destination_masked": mask_email(destination),
        "expires_in_seconds": OTP_TTL_MINUTES * 60,
        "resend_after_seconds": RESEND_COOLDOWN_SECONDS,
    }
    if get_settings().auth_dev_expose_otp:
        payload["dev_otp"] = _last_dev_otp(user_id, purpose)
    return payload
