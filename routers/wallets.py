from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from models import Wallet
from schemas import BalanceRes, WalletCreate, WalletRes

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


@router.get("/balance", response_model=BalanceRes)
async def get_total_balance(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Wallet).order_by(Wallet.id))
    wallets = result.scalars().all()
    total = sum((w.balance for w in wallets), Decimal("0.00"))
    return {"total": total, "wallets": wallets}