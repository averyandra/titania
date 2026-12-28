from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from models import Debt, DebtStatus, DebtType, Saving, SavingAllocation, Transaction, Wallet
from schemas import BalanceRes, SavingAllocationRes, SavingRes, WalletCreate, WalletRes, WalletUpdate

router = APIRouter(tags=["Wallets & Balance"])


async def _build_wallet_responses(db: AsyncSession) -> tuple[list[WalletRes], list[SavingRes]]:
    wallets = (await db.execute(select(Wallet).order_by(Wallet.id))).scalars().all()
    savings = (await db.execute(select(Saving).order_by(Saving.id))).scalars().all()
    allocs = (await db.execute(select(SavingAllocation))).scalars().all()

    wallet_name_map = {w.id: w.name for w in wallets}
    saving_locked_map = {s.id: s.is_locked for s in savings}

    locked_per_wallet: dict[int, Decimal] = {w.id: Decimal("0.00") for w in wallets}
    allocs_per_saving: dict[int, list[SavingAllocationRes]] = {s.id: [] for s in savings}
    total_per_saving: dict[int, Decimal] = {s.id: Decimal("0.00") for s in savings}

    for a in allocs:
        total_per_saving[a.saving_id] = total_per_saving.get(a.saving_id, Decimal("0.00")) + a.balance
        if saving_locked_map.get(a.saving_id, False):
            locked_per_wallet[a.wallet_id] = locked_per_wallet.get(a.wallet_id, Decimal("0.00")) + a.balance
        if a.balance > 0:
            allocs_per_saving[a.saving_id].append(
                SavingAllocationRes(
                    wallet_id=a.wallet_id,
                    wallet_name=wallet_name_map.get(a.wallet_id, f"Wallet #{a.wallet_id}"),
                    balance=a.balance,
                )
            )

    wallet_res = [
        WalletRes(
            id=w.id,
            name=w.name,
            balance=w.balance,
            locked_saving_balance=locked_per_wallet.get(w.id, Decimal("0.00")),
            available_balance=w.balance - locked_per_wallet.get(w.id, Decimal("0.00")),
        )
        for w in wallets
    ]

    saving_res = [
        SavingRes(
            id=s.id,
            name=s.name,
            balance=total_per_saving.get(s.id, Decimal("0.00")),
            target=s.target,
            is_locked=s.is_locked,
            notes=s.notes,
            created_at=s.created_at,
            allocations=allocs_per_saving.get(s.id, []),
        )
        for s in savings
    ]

    return wallet_res, saving_res


@router.post("/wallets", response_model=WalletRes, status_code=status.HTTP_201_CREATED)
async def create_wallet(payload: WalletCreate, db: AsyncSession = Depends(get_db)):
    exists = await db.execute(select(Wallet).where(Wallet.name == payload.name))
    if exists.scalars().first():
        raise HTTPException(status_code=400, detail="Wallet name already exists")

    wallet = Wallet(name=payload.name, balance=payload.balance)
    db.add(wallet)
    await db.commit()
    await db.refresh(wallet)
    return WalletRes(
        id=wallet.id,
        name=wallet.name,
        balance=wallet.balance,
        locked_saving_balance=Decimal("0.00"),
        available_balance=wallet.balance,
    )


@router.get("/wallets", response_model=list[WalletRes])
async def get_wallets(db: AsyncSession = Depends(get_db)):
    wallet_res, _ = await _build_wallet_responses(db)
    return wallet_res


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
    wallet_res, _ = await _build_wallet_responses(db)
    return next(w for w in wallet_res if w.id == wallet_id)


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
    wallet_res, saving_res = await _build_wallet_responses(db)
    pending_list = (
        await db.execute(select(Debt).where(Debt.status == DebtStatus.PENDING))
    ).scalars().all()

    total = sum((w.balance for w in wallet_res), Decimal("0.00"))
    saving_total = sum((s.balance for s in saving_res), Decimal("0.00"))
    locked_total = sum((s.balance for s in saving_res if s.is_locked), Decimal("0.00"))
    free_to_spend = total - locked_total

    pending_receivables = sum(
        (d.amount for d in pending_list if d.type == DebtType.RECEIVABLE),
        Decimal("0.00"),
    )
    pending_debts = sum(
        (d.amount for d in pending_list if d.type == DebtType.DEBT),
        Decimal("0.00"),
    )

    return BalanceRes(
        total=total,
        saving_total=saving_total,
        locked_total=locked_total,
        free_to_spend=free_to_spend,
        pending_receivables=pending_receivables,
        pending_debts=pending_debts,
        wallets=wallet_res,
        savings=saving_res,
    )