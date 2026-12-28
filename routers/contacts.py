from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from models import Contact, Debt
from schemas import ContactCreate, ContactRes, ContactUpdate

router = APIRouter(prefix="/contacts", tags=["Contacts"])


@router.post("", response_model=ContactRes, status_code=status.HTTP_201_CREATED)
async def create_contact(payload: ContactCreate, db: AsyncSession = Depends(get_db)):
    exists = await db.execute(select(Contact).where(Contact.name == payload.name))
    if exists.scalars().first():
        raise HTTPException(status_code=400, detail="Contact name already exists")

    contact = Contact(name=payload.name, notes=payload.notes)
    db.add(contact)
    await db.commit()
    await db.refresh(contact)
    return contact


@router.get("", response_model=list[ContactRes])
async def get_contacts(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Contact).order_by(Contact.name))
    return result.scalars().all()


@router.patch("/{contact_id}", response_model=ContactRes)
async def update_contact(
    contact_id: int, payload: ContactUpdate, db: AsyncSession = Depends(get_db)
):
    contact = await db.get(Contact, contact_id)
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")

    if payload.name is not None and payload.name != contact.name:
        exists = await db.execute(select(Contact).where(Contact.name == payload.name))
        if exists.scalars().first():
            raise HTTPException(status_code=400, detail="Contact name already exists")
        contact.name = payload.name

    if payload.notes is not None:
        contact.notes = payload.notes

    await db.commit()
    await db.refresh(contact)
    return contact


@router.delete("/{contact_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_contact(contact_id: int, db: AsyncSession = Depends(get_db)):
    contact = await db.get(Contact, contact_id)
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")

    has_debt = await db.execute(
        select(Debt.id).where(Debt.contact_id == contact_id).limit(1)
    )
    if has_debt.scalars().first():
        raise HTTPException(
            status_code=400,
            detail="Cannot delete contact used in debts/receivables",
        )

    await db.delete(contact)
    await db.commit()
    return None