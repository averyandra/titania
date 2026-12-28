import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, Query
from google import genai
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database import get_db
from models import AiAuditLog, Category, Saving, SavingAllocation, Transaction, Wallet
from schemas import AiAuditReq, AiAuditRes

router = APIRouter(prefix="/ai", tags=["AI Audit"])


def _json_default(obj):
    if isinstance(obj, Decimal):
        return float(obj)
    if isinstance(obj, datetime):
        return obj.isoformat()
    return str(obj)


async def _build_financial_snapshot(db: AsyncSession, days: int = 30) -> str:
    wallets = (await db.execute(select(Wallet))).scalars().all()
    savings = (await db.execute(select(Saving))).scalars().all()
    allocs = (await db.execute(select(SavingAllocation))).scalars().all()
    categories = {c.id: c.name for c in (await db.execute(select(Category))).scalars().all()}

    since = datetime.now(timezone.utc) - timedelta(days=days)
    txs = (
        await db.execute(
            select(Transaction)
            .where(Transaction.created_at >= since)
            .order_by(Transaction.created_at.desc())
            .limit(200)
        )
    ).scalars().all()

    # Hitung total saldo per tabungan dari SavingAllocation
    saving_balances: dict[int, Decimal] = {s.id: Decimal("0.00") for s in savings}
    for a in allocs:
        saving_balances[a.saving_id] = saving_balances.get(a.saving_id, Decimal("0.00")) + a.balance

    wallet_total = sum((w.balance for w in wallets), Decimal("0.00"))
    locked_total = sum(
        (saving_balances.get(s.id, Decimal("0.00")) for s in savings if s.is_locked),
        Decimal("0.00"),
    )

    snapshot = {
        "wallet_total": wallet_total,
        "locked_saving_total": locked_total,
        "free_to_spend": wallet_total - locked_total,
        "wallets": [{"name": w.name, "balance": w.balance} for w in wallets],
        "savings": [
            {
                "name": s.name,
                "balance": saving_balances.get(s.id, Decimal("0.00")),
                "is_locked": s.is_locked,
                "target": s.target,
            }
            for s in savings
        ],
        "recent_transactions": [
            {
                "name": t.name,
                "type": t.type.value,
                "amount": t.amount,
                "category": categories.get(t.category_id, "Tanpa Kategori"),
                "rating": t.rating,
                "date": t.created_at,
            }
            for t in txs
        ],
    }
    return json.dumps(snapshot, default=_json_default, ensure_ascii=False)


def _call_gemini(client: genai.Client, model: str, prompt: str) -> str:
    resp = client.models.generate_content(model=model, contents=prompt)
    return resp.text or "Tidak ada respons dari model."


@router.post("/audit", response_model=AiAuditRes)
async def run_ai_audit(payload: AiAuditReq, db: AsyncSession = Depends(get_db)):
    if not settings.gemini_api_key:
        raise HTTPException(
            status_code=500, detail="GEMINI_API_KEY is not configured in .env"
        )

    days = 7 if payload.mode == "daily" else 30
    snapshot_json = await _build_financial_snapshot(db, days=days)

    user_q = payload.question or (
        "Berikan ringkasan singkat kondisi keuangan hari ini dan 1-2 saran praktis."
        if payload.mode == "daily"
        else "Lakukan deep audit keuangan 30 hari terakhir: evaluasi pos pengeluaran terbesar, kesehatan rasio tabungan vs uang bebas pakai, anomali, dan rencana perbaikan bulan depan."
    )

    prompt = (
        "Kamu adalah asisten auditor keuangan pribadi untuk aplikasi Titania Cashflow. "
        "Jawab dalam bahasa Indonesia yang ringkas, objektif, dan langsung ke poin.\n\n"
        f"Data keuangan ({days} hari terakhir):\n{snapshot_json}\n\n"
        f"Instruksi:\n{user_q}"
    )

    client = genai.Client(api_key=settings.gemini_api_key)
    model_used = settings.ai_model_daily if payload.mode == "daily" else settings.ai_model_deep

    try:
        answer = _call_gemini(client, model_used, prompt)
    except Exception as primary_err:
        # Fallback otomatis ke gemini-3.1-flash-lite jika model daily sedang sibuk
        if payload.mode == "daily":
            try:
                model_used = settings.ai_model_fallback
                answer = _call_gemini(client, model_used, prompt)
            except Exception as fallback_err:
                raise HTTPException(
                    status_code=502,
                    detail=f"Primary ({settings.ai_model_daily}) & fallback ({settings.ai_model_fallback}) failed: {fallback_err}",
                )
        else:
            raise HTTPException(
                status_code=502, detail=f"Deep audit model ({model_used}) failed: {primary_err}"
            )

    log = AiAuditLog(
        mode=payload.mode,
        model_used=model_used,
        prompt=user_q,
        response=answer,
    )
    db.add(log)
    await db.commit()
    await db.refresh(log)
    return log


@router.get("/logs", response_model=list[AiAuditRes])
async def get_ai_logs(
    limit: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(AiAuditLog).order_by(AiAuditLog.created_at.desc()).limit(limit)
    )
    return result.scalars().all()