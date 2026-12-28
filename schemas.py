from datetime import datetime
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field
from models import CategoryType, DebtStatus, DebtType, TransactionType

# --- Wallet ---
class WalletCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=50)
    balance: Decimal = Field(default=Decimal("0.00"), ge=0)


class WalletUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=50)
    balance: Optional[Decimal] = Field(default=None, ge=0)


class WalletRes(BaseModel):
    id: int
    name: str
    balance: Decimal                      # Total fisik di wallet (misal GoPay 100k)
    locked_saving_balance: Decimal = Decimal("0.00")  # Total yang dikunci di tabungan (20k)
    available_balance: Decimal = Decimal("0.00")      # Dana bebas pakai di wallet (80k)
    model_config = ConfigDict(from_attributes=True)


# --- Saving (Multi-Tabungan per Wallet) ---
class SavingAllocationRes(BaseModel):
    wallet_id: int
    wallet_name: str
    balance: Decimal


class SavingCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=50)
    target: Optional[Decimal] = Field(default=None, gt=0)
    is_locked: bool = True
    notes: Optional[str] = None


class SavingUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=50)
    target: Optional[Decimal] = Field(default=None, gt=0)
    is_locked: Optional[bool] = None
    notes: Optional[str] = None


class SavingAllocate(BaseModel):
    wallet_id: int
    amount: Decimal = Field(..., gt=0)
    direction: str = Field(default="deposit", pattern="^(deposit|withdraw)$")
    notes: Optional[str] = None


class SavingRes(BaseModel):
    id: int
    name: str
    balance: Decimal                      # Total akumulasi dari semua wallet
    target: Optional[Decimal]
    is_locked: bool
    notes: Optional[str]
    created_at: datetime
    allocations: list[SavingAllocationRes] = []  # Detail: ada di wallet mana saja
    model_config = ConfigDict(from_attributes=True)


# --- Balance / Networth ---
class BalanceRes(BaseModel):
    total: Decimal              # Total uang fisik seluruh wallet
    saving_total: Decimal       # Total seluruh tabungan
    locked_total: Decimal       # Total tabungan terkunci (is_locked=True)
    free_to_spend: Decimal      # Total uang bebas pakai (total - locked_total)
    pending_receivables: Decimal = Decimal("0.00")
    pending_debts: Decimal = Decimal("0.00")
    wallets: list[WalletRes]
    savings: list[SavingRes]


# --- Category ---
class CategoryCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=50)
    type: CategoryType
    parent_id: Optional[int] = None


class CategoryUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=50)
    type: Optional[CategoryType] = None
    parent_id: Optional[int] = None


class CategoryRes(BaseModel):
    id: int
    name: str
    type: CategoryType
    parent_id: Optional[int]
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


class TransactionUpdate(BaseModel):
    wallet_id: Optional[int] = None
    category_id: Optional[int] = None
    type: Optional[TransactionType] = None
    amount: Optional[Decimal] = Field(default=None, gt=0)
    name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    notes: Optional[str] = None
    rating: Optional[int] = Field(default=None, ge=1, le=5)


class TransferCreate(BaseModel):
    from_wallet_id: int
    to_wallet_id: int
    amount: Decimal = Field(..., gt=0)
    admin_fee: Decimal = Field(default=Decimal("0.00"), ge=0)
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


# --- Summary / Analytics ---
class CategoryBreakdown(BaseModel):
    category_id: Optional[int]
    category_name: str
    total: Decimal
    count: int
    percentage: float


# --- Summary / Analytics ---
class SummaryRes(BaseModel):
    days: int
    total_income: Decimal
    total_expense: Decimal
    total_refund: Decimal
    net_cashflow: Decimal
    expense_count: int
    income_count: int
    daily_avg_expense: Decimal
    daily_avg_income: Decimal
    median_expense: Decimal
    median_income: Decimal
    max_expense: Decimal
    min_expense: Decimal
    pending_receivables: Decimal = Decimal("0.00")
    pending_debts: Decimal = Decimal("0.00")
    by_category: list[CategoryBreakdown]


# --- AI Audit ---
class AiAuditReq(BaseModel):
    mode: str = Field(default="daily", pattern="^(daily|deep)$")
    question: Optional[str] = None


class AiAuditRes(BaseModel):
    id: int
    mode: str
    model_used: str
    prompt: Optional[str]
    response: str
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

# --- Contact ---
class ContactCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    notes: Optional[str] = None


class ContactUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=80)
    notes: Optional[str] = None


class ContactRes(BaseModel):
    id: int
    name: str
    notes: Optional[str]
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


# --- Debt / Receivable (Titip Barang & Multi Hutang/Piutang) ---
class DebtCreate(BaseModel):
    contact_id: int
    category_id: Optional[int] = None
    source_wallet_id: int
    type: DebtType
    item_name: str = Field(..., min_length=1, max_length=100)
    amount: Decimal = Field(..., gt=0)
    notes: Optional[str] = None


class DebtUpdate(BaseModel):
    contact_id: Optional[int] = None
    category_id: Optional[int] = None
    item_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    notes: Optional[str] = None


class DebtSettle(BaseModel):
    target_wallet_id: int
    paid_amount: Decimal = Field(..., gt=0)
    notes: Optional[str] = None


class DebtRes(BaseModel):
    id: int
    contact_id: int
    category_id: Optional[int]
    type: DebtType
    item_name: str
    amount: Decimal
    source_wallet_id: int
    paid_amount: Optional[Decimal]
    target_wallet_id: Optional[int]
    difference: Optional[Decimal]
    status: DebtStatus
    notes: Optional[str]
    created_at: datetime
    settled_at: Optional[datetime]
    model_config = ConfigDict(from_attributes=True)


# --- General ---
class RootRes(BaseModel):
    msg: str
    version: str