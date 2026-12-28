from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from models import (
    Category,
    Contact,
    Debt,
    DebtStatus,
    DebtType,
    Transaction,
    TransactionType,
    Wallet,
)
from schemas import DebtCreate, DebtRes, DebtSettle, DebtUpdate

router = APIRouter(prefix="/debts", tags=["Debts & Receivables"])


@router.post("", response_model=DebtRes, status_code=status.HTTP_201_CREATED)
async def create_debt(payload: DebtCreate, db: AsyncSession = Depends(get_db)):
    contact = await db.get(Contact, payload.contact_id)
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")

    wallet = await db.get(Wallet, payload.source_wallet_id)
    if not wallet:
        raise HTTPException(status_code=404, detail="Source wallet not found")

    if payload.category_id is not None:
        cat = await db.get(Category, payload.category_id)
        if not cat:
            raise HTTPException(status_code=404, detail="Category not found")

    # Receivable (talangan/piutang) -> uang keluar dari wallet asal
    # Debt (hutang/pinjam) -> uang masuk ke wallet asal
    if payload.type == DebtType.RECEIVABLE:
        if wallet.balance < payload.amount:
            raise HTTPException(
                status_code=400,
                detail=f"Saldo {wallet.name} tidak cukup (tersedia: {wallet.balance})",
            )
        wallet.balance -= payload.amount
    else:
        wallet.balance += payload.amount

    debt = Debt(
        contact_id=payload.contact_id,
        category_id=payload.category_id,
        source_wallet_id=payload.source_wallet_id,
        type=payload.type,
        item_name=payload.item_name,
        amount=payload.amount,
        notes=payload.notes,
        status=DebtStatus.PENDING,
    )
    db.add(debt)
    await db.commit()
    await db.refresh(debt)
    return debt


@router.get("", response_model=list[DebtRes])
async def get_debts(
    debt_type: Optional[DebtType] = Query(default=None, alias="type"),
    debt_status: Optional[DebtStatus] = Query(default=None, alias="status"),
    contact_id: Optional[int] = None,
    category_id: Optional[int] = None,
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Debt).order_by(Debt.status, Debt.created_at.desc(), Debt.id.desc())
    if debt_type is not None:
        stmt = stmt.where(Debt.type == debt_type)
    if debt_status is not None:
        stmt = stmt.where(Debt.status == debt_status)
    if contact_id is not None:
        stmt = stmt.where(Debt.contact_id == contact_id)
    if category_id is not None:
        stmt = stmt.where(Debt.category_id == category_id)

    result = await db.execute(stmt)
    return result.scalars().all()


@router.patch("/{debt_id}", response_model=DebtRes)
async def update_debt(
    debt_id: int, payload: DebtUpdate, db: AsyncSession = Depends(get_db)
):
    debt = await db.get(Debt, debt_id)
    if not debt:
        raise HTTPException(status_code=404, detail="Debt/Receivable not found")

    if payload.contact_id is not None:
        contact = await db.get(Contact, payload.contact_id)
        if not contact:
            raise HTTPException(status_code=404, detail="Contact not found")
        debt.contact_id = payload.contact_id

    if payload.category_id is not None:
        cat = await db.get(Category, payload.category_id)
        if not cat:
            raise HTTPException(status_code=404, detail="Category not found")
        debt.category_id = payload.category_id

    if payload.item_name is not None:
        debt.item_name = payload.item_name
    if payload.notes is not None:
        debt.notes = payload.notes

    await db.commit()
    await db.refresh(debt)
    return debt


@router.post("/{debt_id}/settle", response_model=DebtRes)
async def settle_debt(
    debt_id: int, payload: DebtSettle, db: AsyncSession = Depends(get_db)
):
    debt = await db.get(Debt, debt_id)
    if not debt:
        raise HTTPException(status_code=404, detail="Debt/Receivable not found")
    if debt.status == DebtStatus.PAID:
        raise HTTPException(status_code=400, detail="Record is already settled (Paid)")

    target_wallet = await db.get(Wallet, payload.target_wallet_id)
    if not target_wallet:
        raise HTTPException(status_code=404, detail="Target wallet not found")

    diff = payload.paid_amount - debt.amount  # +lebih / -kurang

    if debt.type == DebtType.RECEIVABLE:
        # Orang lain mengganti ke kita -> saldo wallet tujuan bertambah
        target_wallet.balance += payload.paid_amount
        if diff > 0:
            db.add(
                Transaction(
                    wallet_id=target_wallet.id,
                    category_id=None,
                    type=TransactionType.INCOME,
                    amount=diff,
                    name=f"Selisih Lebih Titipan - {debt.item_name}",
                    notes=payload.notes or debt.notes,
                )
            )
        elif diff < 0:
            db.add(
                Transaction(
                    wallet_id=target_wallet.id,
                    category_id=None,
                    type=TransactionType.EXPENSE,
                    amount=abs(diff),
                    name=f"Selisih Kurang Titipan - {debt.item_name}",
                    notes=payload.notes or debt.notes,
                )
            )
    else:  # DebtType.DEBT (kita membayar hutang)
        if target_wallet.balance < payload.paid_amount:
            raise HTTPException(
                status_code=400,
                detail=f"Saldo {target_wallet.name} tidak cukup (tersedia: {target_wallet.balance})",
            )
        target_wallet.balance -= payload.paid_amount
        if diff > 0:
            # Bayar lebih (bunga/denda/tip) -> Expense
            db.add(
                Transaction(
                    wallet_id=target_wallet.id,
                    category_id=None,
                    type=TransactionType.EXPENSE,
                    amount=diff,
                    name=f"Selisih Lebih Bayar Hutang - {debt.item_name}",
                    notes=payload.notes or debt.notes,
                )
            )
        elif diff < 0:
            # Bayar kurang (diskon/dipotong) -> Income
            db.add(
                Transaction(
                    wallet_id=target_wallet.id,
                    category_id=None,
                    type=TransactionType.INCOME,
                    amount=abs(diff),
                    name=f"Selisih Kurang Bayar Hutang - {debt.item_name}",
                    notes=payload.notes or debt.notes,
                )
            )

    debt.paid_amount = payload.paid_amount
    debt.target_wallet_id = payload.target_wallet_id
    debt.difference = diff
    debt.status = DebtStatus.PAID
    debt.settled_at = datetime.now(timezone.utc)
    if payload.notes:
        debt.notes = (
            f"{debt.notes}\n[Pelunasan] {payload.notes}"
            if debt.notes
            else payload.notes
        )

    await db.commit()
    await db.refresh(debt)
    return debt


@router.delete("/{debt_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_debt(debt_id: int, db: AsyncSession = Depends(get_db)):
    debt = await db.get(Debt, debt_id)
    if not debt:
        raise HTTPException(status_code=404, detail="Debt/Receivable not found")

    if debt.status == DebtStatus.PAID:
        raise HTTPException(
            status_code=400, detail="Cannot delete settled (Paid) record"
        )

    # Kembalikan efek saldo awal jika dihapus saat masih Pending
    src_wallet = await db.get(Wallet, debt.source_wallet_id)
    if src_wallet:
        if debt.type == DebtType.RECEIVABLE:
            src_wallet.balance += debt.amount
        else:
            src_wallet.balance -= debt.amount

    await db.delete(debt)
    await db.commit()
    return None