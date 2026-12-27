from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from models import Saving, Transaction, TransactionType, Wallet
from schemas import SavingAllocate, SavingCreate, SavingRes, SavingUpdate

router = APIRouter(prefix="/savings", tags=["Savings (Multi-Tabungan)"])


@router.post("", response_model=SavingRes, status_code=status.HTTP_201_CREATED)
async def create_saving(payload: SavingCreate, db: AsyncSession = Depends(get_db)):
    exists = await db.execute(select(Saving).where(Saving.name == payload.name))
    if exists.scalars().first():
        raise HTTPException(status_code=400, detail="Saving pocket already exists")

    saving = Saving(
        name=payload.name,
        balance=payload.balance,
        target=payload.target,
        is_locked=payload.is_locked,
        notes=payload.notes,
    )
    db.add(saving)
    await db.commit()
    await db.refresh(saving)
    return saving


@router.get("", response_model=list[SavingRes])
async def get_savings(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Saving).order_by(Saving.id))
    return result.scalars().all()


@router.patch("/{saving_id}", response_model=SavingRes)
async def update_saving(
    saving_id: int, payload: SavingUpdate, db: AsyncSession = Depends(get_db)
):
    saving = await db.get(Saving, saving_id)
    if not saving:
        raise HTTPException(status_code=404, detail="Saving pocket not found")

    if payload.name is not None and payload.name != saving.name:
        exists = await db.execute(select(Saving).where(Saving.name == payload.name))
        if exists.scalars().first():
            raise HTTPException(status_code=400, detail="Saving pocket name already exists")
        saving.name = payload.name

    if payload.balance is not None:
        saving.balance = payload.balance
    if payload.target is not None:
        saving.target = payload.target
    if payload.is_locked is not None:
        saving.is_locked = payload.is_locked
    if payload.notes is not None:
        saving.notes = payload.notes

    await db.commit()
    await db.refresh(saving)
    return saving


@router.post("/{saving_id}/allocate", response_model=SavingRes)
async def allocate_saving(
    saving_id: int, payload: SavingAllocate, db: AsyncSession = Depends(get_db)
):
    saving = await db.get(Saving, saving_id)
    if not saving:
        raise HTTPException(status_code=404, detail="Saving pocket not found")

    wallet = await db.get(Wallet, payload.wallet_id)
    if not wallet:
        raise HTTPException(status_code=404, detail="Wallet not found")

    if payload.direction == "deposit":
        if wallet.balance < payload.amount:
            raise HTTPException(status_code=400, detail="Insufficient wallet balance")
        wallet.balance -= payload.amount
        saving.balance += payload.amount
        tx_type = TransactionType.TRANSFER_OUT
        tx_name = f"Alokasi ke Tabungan {saving.name}"
    else:  # withdraw
        if saving.balance < payload.amount:
            raise HTTPException(status_code=400, detail="Insufficient saving balance")
        saving.balance -= payload.amount
        wallet.balance += payload.amount
        tx_type = TransactionType.TRANSFER_IN
        tx_name = f"Tarik dari Tabungan {saving.name}"

    tx = Transaction(
        wallet_id=wallet.id,
        category_id=None,
        type=tx_type,
        amount=payload.amount,
        name=tx_name,
        notes=payload.notes,
    )
    db.add(tx)
    await db.commit()
    await db.refresh(saving)
    return saving


@router.delete("/{saving_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_saving(saving_id: int, db: AsyncSession = Depends(get_db)):
    saving = await db.get(Saving, saving_id)
    if not saving:
        raise HTTPException(status_code=404, detail="Saving pocket not found")

    await db.delete(saving)
    await db.commit()
    return None