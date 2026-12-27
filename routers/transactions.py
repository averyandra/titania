from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from models import Category, Transaction, TransactionType, Wallet
from schemas import (
    TransactionCreate,
    TransactionRes,
    TransactionUpdate,
    TransferCreate,
)

router = APIRouter(tags=["Transactions"])


def _apply_balance_effect(wallet: Wallet, tx_type: TransactionType, amount):
    if tx_type in (TransactionType.EXPENSE, TransactionType.TRANSFER_OUT):
        wallet.balance -= amount
    else:  # INCOME, REFUND, TRANSFER_IN
        wallet.balance += amount


def _revert_balance_effect(wallet: Wallet, tx_type: TransactionType, amount):
    if tx_type in (TransactionType.EXPENSE, TransactionType.TRANSFER_OUT):
        wallet.balance += amount
    else:
        wallet.balance -= amount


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
        if category.type.value != payload.type.value:
            raise HTTPException(
                status_code=400,
                detail=f"Category type ({category.type.value}) does not match transaction type ({payload.type.value})",
            )

    _apply_balance_effect(wallet, payload.type, payload.amount)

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


@router.patch("/transactions/{tx_id}", response_model=TransactionRes)
async def update_transaction(
    tx_id: int, payload: TransactionUpdate, db: AsyncSession = Depends(get_db)
):
    tx = await db.get(Transaction, tx_id)
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found")

    if tx.type in (TransactionType.TRANSFER_IN, TransactionType.TRANSFER_OUT):
        raise HTTPException(
            status_code=400, detail="Transfer transactions cannot be edited directly"
        )

    new_type = payload.type if payload.type is not None else tx.type
    if new_type in (TransactionType.TRANSFER_IN, TransactionType.TRANSFER_OUT):
        raise HTTPException(status_code=400, detail="Cannot change type to transfer")

    if payload.category_id is not None:
        cat = await db.get(Category, payload.category_id)
        if not cat:
            raise HTTPException(status_code=404, detail="Category not found")
        if cat.type.value != new_type.value:
            raise HTTPException(
                status_code=400,
                detail=f"Category type ({cat.type.value}) does not match transaction type ({new_type.value})",
            )
        tx.category_id = payload.category_id

    old_wallet = await db.get(Wallet, tx.wallet_id)
    if old_wallet:
        _revert_balance_effect(old_wallet, tx.type, tx.amount)

    new_wallet_id = payload.wallet_id if payload.wallet_id is not None else tx.wallet_id
    new_wallet = await db.get(Wallet, new_wallet_id)
    if not new_wallet:
        raise HTTPException(status_code=404, detail="Target wallet not found")

    new_amount = payload.amount if payload.amount is not None else tx.amount
    _apply_balance_effect(new_wallet, new_type, new_amount)

    tx.wallet_id = new_wallet_id
    tx.type = new_type
    tx.amount = new_amount
    if payload.name is not None:
        tx.name = payload.name
    if payload.notes is not None:
        tx.notes = payload.notes
    if payload.rating is not None:
        tx.rating = payload.rating

    await db.commit()
    await db.refresh(tx)
    return tx


@router.delete("/transactions/{tx_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_transaction(tx_id: int, db: AsyncSession = Depends(get_db)):
    tx = await db.get(Transaction, tx_id)
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found")

    wallet = await db.get(Wallet, tx.wallet_id)
    if wallet:
        _revert_balance_effect(wallet, tx.type, tx.amount)

    await db.delete(tx)
    await db.commit()
    return None


@router.post("/transfer", response_model=list[TransactionRes], status_code=status.HTTP_201_CREATED)
async def transfer_balance(payload: TransferCreate, db: AsyncSession = Depends(get_db)):
    if payload.from_wallet_id == payload.to_wallet_id:
        raise HTTPException(status_code=400, detail="Source and destination wallets must differ")

    src = await db.get(Wallet, payload.from_wallet_id)
    dst = await db.get(Wallet, payload.to_wallet_id)
    if not src or not dst:
        raise HTTPException(status_code=404, detail="One or both wallets not found")

    total_deduct = payload.amount + payload.admin_fee
    if src.balance < total_deduct:
        raise HTTPException(
            status_code=400,
            detail=f"Saldo {src.name} tidak cukup (butuh {total_deduct}, tersedia {src.balance})",
        )

    src.balance -= total_deduct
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
    created_txs = [tx_out, tx_in]

    if payload.admin_fee > 0:
        tx_fee = Transaction(
            wallet_id=src.id,
            category_id=None,
            type=TransactionType.EXPENSE,
            amount=payload.admin_fee,
            name=f"Biaya Admin Transfer ke {dst.name}",
            notes=payload.notes,
        )
        created_txs.append(tx_fee)

    db.add_all(created_txs)
    await db.commit()
    for t in created_txs:
        await db.refresh(t)
    return created_txs


@router.get("/history", response_model=list[TransactionRes])
async def get_history(
    wallet_id: Optional[int] = None,
    category_id: Optional[int] = None,
    tx_type: Optional[TransactionType] = Query(default=None, alias="type"),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Transaction).order_by(Transaction.created_at.desc(), Transaction.id.desc())
    if wallet_id is not None:
        stmt = stmt.where(Transaction.wallet_id == wallet_id)
    if category_id is not None:
        stmt = stmt.where(Transaction.category_id == category_id)
    if tx_type is not None:
        stmt = stmt.where(Transaction.type == tx_type)

    stmt = stmt.limit(limit).offset(offset)
    result = await db.execute(stmt)
    return result.scalars().all()