from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from models import Saving, SavingAllocation, Wallet
from schemas import SavingAllocate, SavingAllocationRes, SavingCreate, SavingRes, SavingUpdate

router = APIRouter(prefix="/savings", tags=["Savings (Multi-Tabungan)"])


async def _serialize_saving(saving: Saving, db: AsyncSession) -> SavingRes:
    allocs = (
        await db.execute(
            select(SavingAllocation).where(SavingAllocation.saving_id == saving.id)
        )
    ).scalars().all()
    wallets = {w.id: w.name for w in (await db.execute(select(Wallet))).scalars().all()}

    total = sum((a.balance for a in allocs), Decimal("0.00"))
    alloc_res = [
        SavingAllocationRes(
            wallet_id=a.wallet_id,
            wallet_name=wallets.get(a.wallet_id, f"Wallet #{a.wallet_id}"),
            balance=a.balance,
        )
        for a in allocs
        if a.balance > 0
    ]
    return SavingRes(
        id=saving.id,
        name=saving.name,
        balance=total,
        target=saving.target,
        is_locked=saving.is_locked,
        notes=saving.notes,
        created_at=saving.created_at,
        allocations=alloc_res,
    )


@router.post("", response_model=SavingRes, status_code=status.HTTP_201_CREATED)
async def create_saving(payload: SavingCreate, db: AsyncSession = Depends(get_db)):
    exists = await db.execute(select(Saving).where(Saving.name == payload.name))
    if exists.scalars().first():
        raise HTTPException(status_code=400, detail="Saving pocket already exists")

    saving = Saving(
        name=payload.name,
        target=payload.target,
        is_locked=payload.is_locked,
        notes=payload.notes,
    )
    db.add(saving)
    await db.commit()
    await db.refresh(saving)
    return await _serialize_saving(saving, db)


@router.get("", response_model=list[SavingRes])
async def get_savings(db: AsyncSession = Depends(get_db)):
    savings = (await db.execute(select(Saving).order_by(Saving.id))).scalars().all()
    return [await _serialize_saving(s, db) for s in savings]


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

    if payload.target is not None:
        saving.target = payload.target
    if payload.is_locked is not None:
        saving.is_locked = payload.is_locked
    if payload.notes is not None:
        saving.notes = payload.notes

    await db.commit()
    await db.refresh(saving)
    return await _serialize_saving(saving, db)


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

    # Hitung total tabungan terkunci di wallet ini saat ini
    existing_allocs = (
        await db.execute(
            select(SavingAllocation, Saving)
            .join(Saving, SavingAllocation.saving_id == Saving.id)
            .where(SavingAllocation.wallet_id == wallet.id)
        )
    ).all()
    locked_in_wallet = sum(
        (alloc.balance for alloc, sav in existing_allocs if sav.is_locked),
        Decimal("0.00"),
    )
    available_in_wallet = wallet.balance - locked_in_wallet

    alloc = (
        await db.execute(
            select(SavingAllocation).where(
                SavingAllocation.saving_id == saving.id,
                SavingAllocation.wallet_id == wallet.id,
            )
        )
    ).scalars().first()

    if payload.direction == "deposit":
        if saving.is_locked and available_in_wallet < payload.amount:
            raise HTTPException(
                status_code=400,
                detail=f"Dana bebas pakai di {wallet.name} tidak cukup (tersedia: {available_in_wallet})",
            )
        if not alloc:
            alloc = SavingAllocation(
                saving_id=saving.id, wallet_id=wallet.id, balance=payload.amount
            )
            db.add(alloc)
        else:
            alloc.balance += payload.amount
    else:  # withdraw
        if not alloc or alloc.balance < payload.amount:
            raise HTTPException(
                status_code=400,
                detail=f"Saldo tabungan {saving.name} di {wallet.name} tidak mencukupi",
            )
        alloc.balance -= payload.amount

    await db.commit()
    return await _serialize_saving(saving, db)


@router.delete("/{saving_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_saving(saving_id: int, db: AsyncSession = Depends(get_db)):
    saving = await db.get(Saving, saving_id)
    if not saving:
        raise HTTPException(status_code=404, detail="Saving pocket not found")

    await db.delete(saving)
    await db.commit()
    return None