import uuid
from typing import Optional
from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.i18n import t
from app.core.security import decode_access_token
from app.models.business import Business, BusinessMembership, User

bearer_scheme = HTTPBearer(auto_error=False)


class BusinessContext:
    def __init__(self, user: User, business: Business, membership: BusinessMembership):
        self.user = user
        self.business = business
        self.membership = membership
        self.business_id = business.id
        self.lang = user.preferred_language or "en"


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")

    payload = decode_access_token(credentials.credentials)
    if not payload or "sub" not in payload:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")

    try:
        user_id = uuid.UUID(payload["sub"])
    except ValueError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token subject")

    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive")
    return user


def get_business_context(
    x_business_id: Optional[str] = Header(default=None, alias="X-Business-Id"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BusinessContext:
    stmt = (
        select(BusinessMembership, Business)
        .join(Business, BusinessMembership.business_id == Business.id)
        .where(
            BusinessMembership.user_id == current_user.id,
            BusinessMembership.is_active.is_(True),
            Business.is_active.is_(True),
        )
    )
    if x_business_id:
        try:
            biz_uuid = uuid.UUID(x_business_id)
        except ValueError:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid X-Business-Id header")
        stmt = stmt.where(BusinessMembership.business_id == biz_uuid)
    else:
        stmt = stmt.order_by(BusinessMembership.is_default.desc(), BusinessMembership.created_at.asc())

    row = db.execute(stmt).first()
    if not row:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=t("forbidden", current_user.preferred_language),
        )
    membership, business = row
    return BusinessContext(user=current_user, business=business, membership=membership)
