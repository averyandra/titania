from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from models import Saving, Transaction, Wallet
from schemas import BalanceRes, WalletCreate, WalletRes, WalletUpdate

router = APIRouter(tags=["Wallets & Balance"])


@router.post("/wallets", response_model=WalletRes, status_code=status.HTTP_201_CREATED)
async def create_wallet(payload: WalletCreate, db: AsyncSession = Depends(get_db)):
    exists = await db.execute(select(Wallet).where(Wallet.name == payload.name))
    if exists.scalars().first():
        raise HTTPException(status_code=400, detail="Wallet name already exists")

    wallet = Wallet(name=payload.name, balance=payload.balance)
    db.add(wallet)
    await db.commit()
    await db.refresh(wallet)
    return wallet


@router.get("/wallets", response_model=list[WalletRes])
async def get_wallets(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Wallet).order_by(Wallet.id))
    return result.scalars().all()


@router.patch("/wallets/{wallet_id}", response_model=WalletRes)
async def update_wallet(
    wallet_id: int, payload: WalletUpdate, db: AsyncSession = Depends(get_db)
):
    wallet = await db.get(Wallet, wallet_id)
    if not wallet:
        raise HTTPException(status_code=404, detail="Wallet not found")

    if payload.name is not None and payload.name != wallet.name:
        exists = await db.execute(select(Wallet).where(Wallet.name == payload.name))
        if exists.scalars().first():
            raise HTTPException(status_code=400, detail="Wallet name already exists")
        wallet.name = payload.name

    if payload.balance is not None:
        wallet.balance = payload.balance

    await db.commit()
    await db.refresh(wallet)
    return wallet


@router.delete("/wallets/{wallet_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_wallet(wallet_id: int, db: AsyncSession = Depends(get_db)):
    wallet = await db.get(Wallet, wallet_id)
    if not wallet:
        raise HTTPException(status_code=404, detail="Wallet not found")

    has_tx = await db.execute(
        select(Transaction.id).where(Transaction.wallet_id == wallet_id).limit(1)
    )
    if has_tx.scalars().first():
        raise HTTPException(
            status_code=400, detail="Cannot delete wallet with existing transactions"
        )

    await db.delete(wallet)
    await db.commit()
    return None


@router.get("/balance", response_model=BalanceRes)
async def get_total_balance(db: AsyncSession = Depends(get_db)):
    wallets = (await db.execute(select(Wallet).order_by(Wallet.id))).scalars().all()
    savings = (await db.execute(select(Saving).order_by(Saving.id))).scalars().all()

    wallet_total = sum((w.balance for w in wallets), Decimal("0.00"))
    saving_total = sum((s.balance for s in savings), Decimal("0.00"))
    locked_total = sum((s.balance for s in savings if s.is_locked), Decimal("0.00"))
    unlocked_saving = saving_total - locked_total

    total = wallet_total + saving_total
    free_to_spend = wallet_total + unlocked_saving

    return {
        "total": total,
        "wallet_total": wallet_total,
        "saving_total": saving_total,
        "locked_total": locked_total,
        "free_to_spend": free_to_spend,
        "wallets": wallets,
        "savings": savings,
    }