from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from models import Category, Transaction, TransactionType, Wallet
from schemas import TransactionCreate, TransactionRes, TransferCreate

router = APIRouter(tags=["Transactions"])


@router.post("/add", response_model=TransactionRes, status_code=status.HTTP_201_CREATED)
async def add_transaction(payload: TransactionCreate, db: AsyncSession = Depends(get_db)):
    if payload.type in (TransactionType.TRANSFER_IN, TransactionType.TRANSFER_OUT):
        raise HTTPException(
            status_code=400, detail="Use POST /transfer for transfers between wallets"
        )

    wallet = await db.get(Wallet, payload.wallet_id)
    if not wallet:
        raise HTTPException(status_code=404, detail="Wallet not found")

    if payload.category_id is not None:
        category = await db.get(Category, payload.category_id)
        if not category:
            raise HTTPException(status_code=404, detail="Category not found")

    if payload.type == TransactionType.EXPENSE:
        wallet.balance -= payload.amount
    else:  # INCOME or REFUND
        wallet.balance += payload.amount

    tx = Transaction(
        wallet_id=payload.wallet_id,
        category_id=payload.category_id,
        type=payload.type,
        amount=payload.amount,
        name=payload.name,
        notes=payload.notes,
        rating=payload.rating,
    )
    db.add(tx)
    await db.commit()
    await db.refresh(tx)
    return tx


@router.post("/transfer", response_model=list[TransactionRes], status_code=status.HTTP_201_CREATED)
async def transfer_balance(payload: TransferCreate, db: AsyncSession = Depends(get_db)):
    if payload.from_wallet_id == payload.to_wallet_id:
        raise HTTPException(status_code=400, detail="Source and destination wallets must differ")

    src = await db.get(Wallet, payload.from_wallet_id)
    dst = await db.get(Wallet, payload.to_wallet_id)
    if not src or not dst:
        raise HTTPException(status_code=404, detail="One or both wallets not found")

    src.balance -= payload.amount
    dst.balance += payload.amount

    tx_out = Transaction(
        wallet_id=src.id,
        category_id=None,
        type=TransactionType.TRANSFER_OUT,
        amount=payload.amount,
        name=f"Transfer to {dst.name}",
        notes=payload.notes,
    )
    tx_in = Transaction(
        wallet_id=dst.id,
        category_id=None,
        type=TransactionType.TRANSFER_IN,
        amount=payload.amount,
        name=f"Transfer from {src.name}",
        notes=payload.notes,
    )
    db.add_all([tx_out, tx_in])
    await db.commit()
    await db.refresh(tx_out)
    await db.refresh(tx_in)
    return [tx_out, tx_in]


@router.get("/history", response_model=list[TransactionRes])
async def get_history(
    wallet_id: Optional[int] = None,
    tx_type: Optional[TransactionType] = Query(default=None, alias="type"),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Transaction).order_by(Transaction.created_at.desc(), Transaction.id.desc())
    if wallet_id is not None:
        stmt = stmt.where(Transaction.wallet_id == wallet_id)
    if tx_type is not None:
        stmt = stmt.where(Transaction.type == tx_type)

    stmt = stmt.limit(limit).offset(offset)
    result = await db.execute(stmt)
    return result.scalars().all()