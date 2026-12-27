from datetime import datetime
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field
from models import TransactionType


# --- Wallet ---
class WalletCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=50)
    balance: Decimal = Field(default=Decimal("0.00"), ge=0)


class WalletRes(BaseModel):
    id: int
    name: str
    balance: Decimal
    model_config = ConfigDict(from_attributes=True)


class BalanceRes(BaseModel):
    total: Decimal
    wallets: list[WalletRes]


# --- Category ---
class CategoryCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=50)


class CategoryRes(BaseModel):
    id: int
    name: str
    model_config = ConfigDict(from_attributes=True)


# --- Transaction ---
class TransactionCreate(BaseModel):
    wallet_id: int
    category_id: Optional[int] = None
    type: TransactionType
    amount: Decimal = Field(..., gt=0)
    name: str = Field(..., min_length=1, max_length=100)
    notes: Optional[str] = None
    rating: Optional[int] = Field(default=None, ge=1, le=5)


class TransferCreate(BaseModel):
    from_wallet_id: int
    to_wallet_id: int
    amount: Decimal = Field(..., gt=0)
    notes: Optional[str] = None


class TransactionRes(BaseModel):
    id: int
    wallet_id: int
    category_id: Optional[int]
    type: TransactionType
    amount: Decimal
    name: str
    notes: Optional[str]
    rating: Optional[int]
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


# --- General ---
class RootRes(BaseModel):
    msg: str