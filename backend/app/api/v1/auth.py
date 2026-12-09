from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.business import BusinessMembership, User
from app.schemas.auth import (
    TokenResponse,
    UserLogin,
    UserOut,
    UserPreferencesUpdate,
    UserRegister,
)
from app.services.auth_service import authenticate_user, register_user_and_business

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenResponse)
def register(payload: UserRegister, db: Session = Depends(get_db)):
    user, business, token = register_user_and_business(db, payload)
    return TokenResponse(
        access_token=token,
        user=UserOut.model_validate(user),
        active_business_id=business.id,
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: UserLogin, db: Session = Depends(get_db)):
    user, business_id, token = authenticate_user(db, payload)
    return TokenResponse(
        access_token=token,
        user=UserOut.model_validate(user),
        active_business_id=business_id,
    )


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    user = db.scalar(
        select(User)
        .options(joinedload(User.memberships).joinedload(BusinessMembership.business))
        .where(User.id == current_user.id)
    )
    return UserOut.model_validate(user)


@router.patch("/preferences", response_model=UserOut)
def update_preferences(
    payload: UserPreferencesUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    if payload.phone is not None:
        current_user.phone = payload.phone
    if payload.preferred_language is not None:
        current_user.preferred_language = payload.preferred_language
    if payload.preferred_theme is not None:
        current_user.preferred_theme = payload.preferred_theme
    db.commit()
    user = db.scalar(
        select(User)
        .options(joinedload(User.memberships).joinedload(BusinessMembership.business))
        .where(User.id == current_user.id)
    )
    return UserOut.model_validate(user)
