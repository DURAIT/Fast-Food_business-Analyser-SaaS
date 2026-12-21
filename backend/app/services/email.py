"""Gmail SMTP delivery for password reset and two-factor codes."""

from __future__ import annotations

import logging
import smtplib
import ssl
from email.message import EmailMessage

from app.config import get_settings

logger = logging.getLogger("spicebooks.email")

PURPOSE_COPY = {
    "password_reset": {
        "subject": "Your SpiceBooks password reset code",
        "heading": "Reset your password",
        "intro": "Use this 6-digit code to choose a new SpiceBooks password.",
    },
    "two_factor_login": {
        "subject": "Your SpiceBooks sign-in code",
        "heading": "Confirm it is you",
        "intro": "Use this 6-digit code to finish signing in to SpiceBooks.",
    },
    "two_factor_setup": {
        "subject": "Your SpiceBooks 2FA setup code",
        "heading": "Turn on email 2FA",
        "intro": "Use this 6-digit code to confirm Gmail two-factor authentication.",
    },
    "recovery_email": {
        "subject": "Verify your SpiceBooks Gmail address",
        "heading": "Verify this Gmail address",
        "intro": "Use this 6-digit code to confirm the Gmail address for recovery and 2FA.",
    },
    "two_factor_disable": {
        "subject": "Your SpiceBooks 2FA disable code",
        "heading": "Turn off email 2FA",
        "intro": "Use this 6-digit code to turn off two-factor authentication.",
    },
}


class EmailDeliveryError(Exception):
    """Raised when a code cannot be delivered and must not be treated as sent."""


def smtp_configured() -> bool:
    settings = get_settings()
    return bool(settings.smtp_host.strip() and settings.smtp_user.strip() and settings.smtp_password.strip())


def mask_email(email: str) -> str:
    local, _, domain = (email or "").partition("@")
    if not domain:
        return "***"
    visible = local[:1] if local else "*"
    return f"{visible}***@{domain}"


def is_gmail_address(email: str) -> bool:
    domain = (email or "").strip().lower().rsplit("@", 1)[-1]
    return domain in {"gmail.com", "googlemail.com"}


def build_otp_email(purpose: str, code: str, minutes: int) -> tuple[str, str, str]:
    copy = PURPOSE_COPY.get(purpose, PURPOSE_COPY["password_reset"])
    subject = copy["subject"]
    text = (
        f"{copy['heading']}\n\n"
        f"{copy['intro']}\n\n"
        f"Code: {code}\n\n"
        f"This code expires in {minutes} minutes and can be used once.\n"
        "If you did not ask for this, you can ignore this email.\n"
    )
    html = f"""\
<!DOCTYPE html>
<html lang="en">
  <body style="margin:0;padding:24px;background:#f3ecdf;font-family:Georgia,serif;color:#1f1a17;">
    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:520px;margin:0 auto;background:#fffaf3;border:1px solid #eadfce;border-radius:16px;">
      <tr>
        <td style="padding:28px 28px 8px;font-size:28px;font-weight:700;">SpiceBooks</td>
      </tr>
      <tr>
        <td style="padding:0 28px 8px;font-size:22px;">{copy["heading"]}</td>
      </tr>
      <tr>
        <td style="padding:0 28px 16px;font-family:Arial,sans-serif;font-size:15px;line-height:1.5;color:#57534e;">
          {copy["intro"]}
        </td>
      </tr>
      <tr>
        <td style="padding:8px 28px 16px;">
          <div style="letter-spacing:8px;font-size:32px;font-weight:700;background:#1f1a17;color:#fffaf3;border-radius:12px;padding:16px 12px;text-align:center;font-family:Arial,sans-serif;">
            {code}
          </div>
        </td>
      </tr>
      <tr>
        <td style="padding:0 28px 28px;font-family:Arial,sans-serif;font-size:13px;line-height:1.5;color:#78716c;">
          This code expires in {minutes} minutes and can be used once.
          If you did not ask for this, you can ignore this email.
        </td>
      </tr>
    </table>
  </body>
</html>
"""
    return subject, text, html


def send_email(to_address: str, subject: str, text_body: str, html_body: str) -> None:
    settings = get_settings()
    if not smtp_configured():
        if settings.auth_dev_expose_otp:
            logger.warning(
                "SMTP is not configured. AUTH_DEV_EXPOSE_OTP is on, so the email to %s was not sent.",
                mask_email(to_address),
            )
            return
        logger.error("SMTP is not configured. Set SMTP_HOST, SMTP_USER, and SMTP_PASSWORD.")
        raise EmailDeliveryError(
            "Email delivery is not configured. Set Gmail SMTP in the server .env file."
        )

    from_address = (settings.smtp_from or settings.smtp_user).strip()
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = from_address
    message["To"] = to_address
    message.set_content(text_body)
    message.add_alternative(html_body, subtype="html")

    host = settings.smtp_host.strip()
    port = int(settings.smtp_port)
    user = settings.smtp_user.strip()
    password = settings.smtp_password
    try:
        if port == 465:
            context = ssl.create_default_context()
            with smtplib.SMTP_SSL(host, port, timeout=20, context=context) as smtp:
                smtp.login(user, password)
                smtp.send_message(message)
        else:
            with smtplib.SMTP(host, port, timeout=20) as smtp:
                smtp.ehlo()
                if settings.smtp_use_tls:
                    smtp.starttls(context=ssl.create_default_context())
                    smtp.ehlo()
                smtp.login(user, password)
                smtp.send_message(message)
    except EmailDeliveryError:
        raise
    except Exception as exc:
        logger.exception("Could not send email to %s", mask_email(to_address))
        raise EmailDeliveryError("Could not send the email. Try again in a minute.") from exc


def send_otp_email(to_address: str, purpose: str, code: str, minutes: int) -> None:
    subject, text_body, html_body = build_otp_email(purpose, code, minutes)
    send_email(to_address, subject, text_body, html_body)
    logger.info("Sent %s email to %s", purpose, mask_email(to_address))
