from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import create_access_token, hash_password, verify_password
from app.database import get_db
from app.deps import get_current_user
from app.models import Shop, User
from app.schemas import (
    ChangePasswordIn,
    DisableTwoFactorIn,
    ForgotPasswordIn,
    LoginIn,
    OtpCodeIn,
    RecoveryEmailIn,
    RegisterIn,
    ResetPasswordIn,
    ShopPatch,
    TwoFactorResendIn,
    TwoFactorVerifyIn,
)
from app.seed import apply_starter_menu
from app.services import account_security
from app.services.shop_view import shop_payload, user_payload

router = APIRouter(prefix="/api/auth", tags=["auth"])
shop_router = APIRouter(prefix="/api/shop", tags=["shop"])


@router.post("/register")
def register(body: RegisterIn, db: Session = Depends(get_db)):
    email = body.email.lower()
    if db.query(User).filter(User.email == email).one_or_none():
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    market_key = "salem" if "salem" in (body.city or "").lower() else "generic"
    shop = Shop(
        name=body.shop_name.strip(),
        address=body.address.strip(),
        city=body.city.strip(),
        whatsapp_number=body.whatsapp_number.strip(),
        profile_source="owner",
        books_are_sample=False,
        market_key=market_key,
    )
    db.add(shop)
    db.flush()
    user = User(
        shop_id=shop.id,
        email=email,
        password_hash=hash_password(body.password),
        full_name=body.full_name.strip(),
        role="owner",
        two_factor_enabled=False,
        recovery_email_verified=False,
    )
    db.add(user)
    if body.starter_menu:
        apply_starter_menu(db, shop)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Could not create the shop") from exc
    db.refresh(user)
    db.refresh(shop)
    return _token(user)


@router.post("/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == body.email.lower()).one_or_none()
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if user.two_factor_enabled:
        return account_security.start_two_factor_login(db, user)
    return _token(user)


@router.post("/login/2fa")
def login_two_factor(body: TwoFactorVerifyIn, db: Session = Depends(get_db)):
    user = account_security.verify_two_factor_login(db, body.challenge_token, body.code)
    db.refresh(user)
    return _token(user)


@router.post("/login/2fa/resend")
def login_two_factor_resend(body: TwoFactorResendIn, db: Session = Depends(get_db)):
    return account_security.resend_two_factor_login(db, body.challenge_token)


@router.post("/password/forgot")
def forgot_password(body: ForgotPasswordIn, db: Session = Depends(get_db)):
    return account_security.request_password_reset(db, body.email)


@router.post("/password/reset")
def reset_password(body: ResetPasswordIn, db: Session = Depends(get_db)):
    account_security.reset_password(db, body.email, body.code, body.new_password, body.confirm_password)
    return {"ok": True, "message": "Password updated. You can sign in with the new password."}


@router.post("/password/change")
def change_password(
    body: ChangePasswordIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    account_security.change_password(
        db, user, body.current_password, body.new_password, body.confirm_password
    )
    return {"ok": True, "message": "Password updated."}


@router.get("/security")
def read_security(user: User = Depends(get_current_user)):
    return account_security.security_payload(user)


@router.post("/security/recovery-email")
def request_recovery_email(
    body: RecoveryEmailIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return account_security.request_recovery_email(db, user, body.recovery_email)


@router.post("/security/recovery-email/verify")
def verify_recovery_email(
    body: OtpCodeIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return account_security.confirm_recovery_email(db, user, body.code)


@router.post("/security/2fa/enable")
def enable_two_factor(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return account_security.start_enable_two_factor(db, user)


@router.post("/security/2fa/enable/confirm")
def confirm_two_factor(
    body: OtpCodeIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return account_security.confirm_enable_two_factor(db, user, body.code)


@router.post("/security/2fa/disable/code")
def send_disable_two_factor_code(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return account_security.start_disable_two_factor(db, user)


@router.post("/security/2fa/disable")
def disable_two_factor(
    body: DisableTwoFactorIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return account_security.disable_two_factor(db, user, body.current_password, body.code)


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return user_payload(user)


@shop_router.patch("")
def update_shop(body: ShopPatch, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    shop = user.shop
    data = body.model_dump(exclude_unset=True)
    for key, value in data.items():
        if isinstance(value, str):
            value = value.strip()
        setattr(shop, key, value)
    if "city" in data:
        shop.market_key = "salem" if "salem" in (shop.city or "").lower() else "generic"
    db.commit()
    db.refresh(shop)
    return shop_payload(shop)


@shop_router.get("")
def read_shop(user: User = Depends(get_current_user)):
    return shop_payload(user.shop)


def _token(user: User) -> dict:
    return {
        "access_token": create_access_token(user.id),
        "token_type": "bearer",
        "user": user_payload(user),
    }
