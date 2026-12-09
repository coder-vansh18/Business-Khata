from datetime import date
from decimal import Decimal
import uuid
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.i18n import t
from app.core.security import create_access_token, hash_password, verify_password
from app.models.accounting import AuditLog, OpeningBalance
from app.models.business import Business, BusinessMembership, User
from app.models.payment import CashAccount
from app.schemas.auth import BusinessCreate, UserLogin, UserRegister


def _ensure_cash_accounts(db: Session, business_id: uuid.UUID, opening_cash: Decimal, opening_bank: Decimal, as_of: date) -> None:
    cash_acc = CashAccount(
        business_id=business_id,
        account_type="cash",
        name="Cash in Hand",
        opening_balance=opening_cash,
        current_balance=opening_cash,
    )
    bank_acc = CashAccount(
        business_id=business_id,
        account_type="bank",
        name="Bank / UPI",
        opening_balance=opening_bank,
        current_balance=opening_bank,
    )
    db.add_all([cash_acc, bank_acc])
    if opening_cash != Decimal("0.00"):
        db.add(
            OpeningBalance(
                business_id=business_id,
                entity_type="cash",
                entity_id=cash_acc.id,
                amount=opening_cash,
                as_of_date=as_of,
                notes="Initial opening cash balance",
            )
        )
    if opening_bank != Decimal("0.00"):
        db.add(
            OpeningBalance(
                business_id=business_id,
                entity_type="bank",
                entity_id=bank_acc.id,
                amount=opening_bank,
                as_of_date=as_of,
                notes="Initial opening bank/UPI balance",
            )
        )


def register_user_and_business(db: Session, payload: UserRegister) -> tuple[User, Business, str]:
    existing = db.scalar(select(User).where(User.email == payload.email.lower()))
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=t("email_exists", payload.preferred_language),
        )

    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name.strip(),
        phone=payload.phone,
        hashed_password=hash_password(payload.password),
        preferred_language=payload.preferred_language,
        preferred_theme="light",
    )
    db.add(user)
    db.flush()

    business = Business(
        name=payload.business_name.strip(),
        currency="INR",
        timezone="Asia/Kolkata",
        costing_method="FIFO",
    )
    db.add(business)
    db.flush()

    membership = BusinessMembership(
        business_id=business.id,
        user_id=user.id,
        role="owner",
        is_default=True,
        is_active=True,
    )
    db.add(membership)
    _ensure_cash_accounts(db, business.id, payload.opening_cash, payload.opening_bank, date.today())

    db.add(
        AuditLog(
            business_id=business.id,
            user_id=user.id,
            action="create",
            entity_type="business",
            entity_id=business.id,
            summary=f"Created business '{business.name}' and owner account",
        )
    )
    db.commit()

    user_loaded = db.scalar(
        select(User)
        .options(joinedload(User.memberships).joinedload(BusinessMembership.business))
        .where(User.id == user.id)
    )
    token = create_access_token(str(user.id), {"business_id": str(business.id)})
    return user_loaded, business, token


def authenticate_user(db: Session, payload: UserLogin) -> tuple[User, uuid.UUID, str]:
    user = db.scalar(
        select(User)
        .options(joinedload(User.memberships).joinedload(BusinessMembership.business))
        .where(User.email == payload.email.lower())
    )
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=t("invalid_credentials", "en"),
        )
    active_memberships = [m for m in user.memberships if m.is_active and m.business.is_active]
    if not active_memberships:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No active business membership")

    default_membership = next((m for m in active_memberships if m.is_default), active_memberships[0])
    token = create_access_token(str(user.id), {"business_id": str(default_membership.business_id)})
    return user, default_membership.business_id, token


def create_additional_business(db: Session, user: User, payload: BusinessCreate) -> Business:
    business = Business(
        name=payload.name.strip(),
        business_type=payload.business_type or "Artificial Jewellery, Semi-Precious Stones & Beads",
        phone=payload.phone,
        address=payload.address,
        city=payload.city,
        state=payload.state,
        gstin=payload.gstin,
        currency="INR",
        timezone="Asia/Kolkata",
        costing_method="FIFO",
    )
    db.add(business)
    db.flush()

    membership = BusinessMembership(
        business_id=business.id,
        user_id=user.id,
        role="owner",
        is_default=False,
        is_active=True,
    )
    db.add(membership)
    _ensure_cash_accounts(
        db,
        business.id,
        payload.opening_cash,
        payload.opening_bank,
        payload.opening_date or date.today(),
    )
    db.commit()
    db.refresh(business)
    return business
