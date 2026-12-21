from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session, joinedload

from app.auth import decode_access_token
from app.database import get_db
from app.models import User

bearer = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or not credentials.credentials:
        raise HTTPException(status_code=401, detail="Sign in required")
    try:
        user_id = decode_access_token(credentials.credentials)
    except PermissionError as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired token") from exc
    user = db.query(User).options(joinedload(User.shop)).filter(User.id == user_id).one_or_none()
    if user is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return user


def scoped(db: Session, model, shop_id: int, object_id: int):
    """Load a row only if it belongs to this shop. Other tenants get 404."""
    row = db.get(model, object_id)
    if row is None or getattr(row, "shop_id", None) != shop_id:
        raise HTTPException(status_code=404, detail="Not found")
    return row
