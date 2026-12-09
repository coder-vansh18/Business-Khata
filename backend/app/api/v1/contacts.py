from datetime import date
from typing import List, Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import BusinessContext, get_business_context
from app.core.database import get_db
from app.core.i18n import t
from app.models.contact import Contact
from app.schemas.contact import ContactCreate, ContactLedgerOut, ContactOut, ContactUpdate
from app.services.contact_service import (
    create_contact,
    get_contact_ledger,
    list_contacts,
    to_contact_out,
    update_contact,
)
from app.services.export_service import generate_ledger_pdf

router = APIRouter(prefix="/contacts", tags=["Contacts"])


@router.get("", response_model=List[ContactOut])
def get_contacts(
    search: Optional[str] = Query(default=None),
    role: Optional[str] = Query(default=None),
    ctx: BusinessContext = Depends(get_business_context),
    db: Session = Depends(get_db),
):
    return list_contacts(db, ctx.business_id, search=search, role=role)


@router.post("", response_model=ContactOut)
def add_contact(
    payload: ContactCreate,
    ctx: BusinessContext = Depends(get_business_context),
    db: Session = Depends(get_db),
):
    return create_contact(db, ctx.business_id, ctx.user.id, payload)


@router.get("/{contact_id}", response_model=ContactOut)
def get_contact(
    contact_id: uuid.UUID,
    ctx: BusinessContext = Depends(get_business_context),
    db: Session = Depends(get_db),
):
    contact = db.scalar(
        select(Contact)
        .options(joinedload(Contact.roles))
        .where(Contact.id == contact_id, Contact.business_id == ctx.business_id)
    )
    if not contact:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=t("not_found", ctx.lang))
    return to_contact_out(db, ctx.business_id, contact)


@router.patch("/{contact_id}", response_model=ContactOut)
def edit_contact(
    contact_id: uuid.UUID,
    payload: ContactUpdate,
    ctx: BusinessContext = Depends(get_business_context),
    db: Session = Depends(get_db),
):
    return update_contact(db, ctx.business_id, ctx.user.id, contact_id, payload, ctx.lang)


@router.get("/{contact_id}/ledger", response_model=ContactLedgerOut)
def contact_ledger(
    contact_id: uuid.UUID,
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    ctx: BusinessContext = Depends(get_business_context),
    db: Session = Depends(get_db),
):
    return get_contact_ledger(db, ctx.business_id, contact_id, start_date, end_date, ctx.lang)


@router.get("/{contact_id}/ledger/pdf")
def contact_ledger_pdf(
    contact_id: uuid.UUID,
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    ctx: BusinessContext = Depends(get_business_context),
    db: Session = Depends(get_db),
):
    ledger = get_contact_ledger(db, ctx.business_id, contact_id, start_date, end_date, ctx.lang)
    pdf_bytes = generate_ledger_pdf(ledger.model_dump(mode="json"), ctx.business.name)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="ledger-{contact_id}.pdf"'},
    )
