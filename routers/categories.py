from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from models import Category, Transaction
from schemas import CategoryCreate, CategoryRes, CategoryUpdate

router = APIRouter(prefix="/categories", tags=["Categories"])


@router.post("", response_model=CategoryRes, status_code=status.HTTP_201_CREATED)
async def create_category(payload: CategoryCreate, db: AsyncSession = Depends(get_db)):
    exists = await db.execute(select(Category).where(Category.name == payload.name))
    if exists.scalars().first():
        raise HTTPException(status_code=400, detail="Category already exists")

    category = Category(name=payload.name)
    db.add(category)
    await db.commit()
    await db.refresh(category)
    return category


@router.get("", response_model=list[CategoryRes])
async def get_categories(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Category).order_by(Category.name))
    return result.scalars().all()


@router.patch("/{category_id}", response_model=CategoryRes)
async def update_category(
    category_id: int, payload: CategoryUpdate, db: AsyncSession = Depends(get_db)
):
    category = await db.get(Category, category_id)
    if not category:
        raise HTTPException(status_code=404, detail="Category not found")

    if payload.name != category.name:
        exists = await db.execute(select(Category).where(Category.name == payload.name))
        if exists.scalars().first():
            raise HTTPException(status_code=400, detail="Category name already exists")
        category.name = payload.name

    await db.commit()
    await db.refresh(category)
    return category


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_category(category_id: int, db: AsyncSession = Depends(get_db)):
    category = await db.get(Category, category_id)
    if not category:
        raise HTTPException(status_code=404, detail="Category not found")

    has_tx = await db.execute(
        select(Transaction.id).where(Transaction.category_id == category_id).limit(1)
    )
    if has_tx.scalars().first():
        raise HTTPException(
            status_code=400, detail="Cannot delete category used in transactions"
        )

    await db.delete(category)
    await db.commit()
    return None