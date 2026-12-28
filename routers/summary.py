from datetime import datetime, timedelta, timezone
from decimal import Decimal
import statistics
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from models import Category, Debt, DebtStatus, DebtType, Transaction, TransactionType
from schemas import CategoryBreakdown, SummaryRes

from typing import Optional


router = APIRouter(prefix="/summary", tags=["Summary & Analytics"])


def _to_dec(val) -> Decimal:
    return Decimal(str(round(val, 2)))


@router.get("", response_model=SummaryRes)
async def get_summary(
    days: int = Query(default=30, ge=1, le=365),
    db: AsyncSession = Depends(get_db),
):
    since = datetime.now(timezone.utc) - timedelta(days=days)
    txs = (
        await db.execute(select(Transaction).where(Transaction.created_at >= since))
    ).scalars().all()
    categories = {
        c.id: c.name for c in (await db.execute(select(Category))).scalars().all()
    }

    incomes = [t.amount for t in txs if t.type == TransactionType.INCOME]
    expenses = [t.amount for t in txs if t.type == TransactionType.EXPENSE]
    refunds = [t.amount for t in txs if t.type == TransactionType.REFUND]

    total_income = sum(incomes, Decimal("0.00"))
    total_expense = sum(expenses, Decimal("0.00"))
    total_refund = sum(refunds, Decimal("0.00"))
    net_cashflow = (total_income + total_refund) - total_expense

    daily_avg_expense = _to_dec(total_expense / Decimal(days)) if days > 0 else Decimal("0.00")
    daily_avg_income = _to_dec(total_income / Decimal(days)) if days > 0 else Decimal("0.00")

    median_expense = _to_dec(statistics.median(expenses)) if expenses else Decimal("0.00")
    median_income = _to_dec(statistics.median(incomes)) if incomes else Decimal("0.00")
    max_expense = max(expenses) if expenses else Decimal("0.00")
    min_expense = min(expenses) if expenses else Decimal("0.00")

    # Breakdown pengeluaran per kategori
    cat_map: dict[Optional[int], dict] = {}
    for t in txs:
        if t.type != TransactionType.EXPENSE:
            continue
        cid = t.category_id
        if cid not in cat_map:
            cat_map[cid] = {
                "category_id": cid,
                "category_name": categories.get(cid, "Tanpa Kategori") if cid else "Tanpa Kategori",
                "total": Decimal("0.00"),
                "count": 0,
            }
        cat_map[cid]["total"] += t.amount
        cat_map[cid]["count"] += 1

    by_category = []
    for item in sorted(cat_map.values(), key=lambda x: x["total"], reverse=True):
        pct = float((item["total"] / total_expense) * 100) if total_expense > 0 else 0.0
        by_category.append(
            CategoryBreakdown(
                category_id=item["category_id"],
                category_name=item["category_name"],
                total=item["total"],
                count=item["count"],
                percentage=round(pct, 2),
            )
        )
    
    pending_list = (
        await db.execute(select(Debt).where(Debt.status == DebtStatus.PENDING))
    ).scalars().all()
    pending_receivables = sum(
        (d.amount for d in pending_list if d.type == DebtType.RECEIVABLE),
        Decimal("0.00"),
    )
    pending_debts = sum(
        (d.amount for d in pending_list if d.type == DebtType.DEBT),
        Decimal("0.00"),
    )

    return SummaryRes(
        days=days,
        total_income=total_income,
        total_expense=total_expense,
        total_refund=total_refund,
        net_cashflow=net_cashflow,
        expense_count=len(expenses),
        income_count=len(incomes),
        daily_avg_expense=daily_avg_expense,
        daily_avg_income=daily_avg_income,
        median_expense=median_expense,
        median_income=median_income,
        max_expense=max_expense,
        min_expense=min_expense,
        by_category=by_category,
        pending_receivables=pending_receivables,
        pending_debts=pending_debts
    )