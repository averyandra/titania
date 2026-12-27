from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from models import Category, CategoryType, Transaction
from schemas import CategoryCreate, CategoryRes, CategoryUpdate

router = APIRouter(prefix="/categories", tags=["Categories"])


@router.post("", response_model=CategoryRes, status_code=status.HTTP_201_CREATED)
async def create_category(payload: CategoryCreate, db: AsyncSession = Depends(get_db)):
    if payload.parent_id is not None:
        parent = await db.get(Category, payload.parent_id)
        if not parent:
            raise HTTPException(status_code=404, detail="Parent category not found")
        if parent.type != payload.type:
            raise HTTPException(
                status_code=400, detail="Sub-category type must match parent category type"
            )

    exists = await db.execute(
        select(Category).where(
            Category.name == payload.name,
            Category.type == payload.type,
            Category.parent_id == payload.parent_id,
        )
    )
    if exists.scalars().first():
        raise HTTPException(status_code=400, detail="Category already exists")

    category = Category(name=payload.name, type=payload.type, parent_id=payload.parent_id)
    db.add(category)
    await db.commit()
    await db.refresh(category)
    return category


@router.get("", response_model=list[CategoryRes])
async def get_categories(
    cat_type: Optional[CategoryType] = Query(default=None, alias="type"),
    parent_id: Optional[int] = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Category).order_by(Category.type, Category.parent_id, Category.name)
    if cat_type is not None:
        stmt = stmt.where(Category.type == cat_type)
    if parent_id is not None:
        stmt = stmt.where(Category.parent_id == parent_id)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.patch("/{category_id}", response_model=CategoryRes)
async def update_category(
    category_id: int, payload: CategoryUpdate, db: AsyncSession = Depends(get_db)
):
    category = await db.get(Category, category_id)
    if not category:
        raise HTTPException(status_code=404, detail="Category not found")

    if payload.parent_id is not None:
        if payload.parent_id == category_id:
            raise HTTPException(status_code=400, detail="Category cannot be its own parent")
        parent = await db.get(Category, payload.parent_id)
        if not parent:
            raise HTTPException(status_code=404, detail="Parent category not found")
        target_type = payload.type or category.type
        if parent.type != target_type:
            raise HTTPException(
                status_code=400, detail="Sub-category type must match parent category type"
            )
        category.parent_id = payload.parent_id

    if payload.name is not None:
        category.name = payload.name
    if payload.type is not None:
        category.type = payload.type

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