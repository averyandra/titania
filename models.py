from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Optional
from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column
from database import Base


class TransactionType(StrEnum):
    INCOME = "Income"
    EXPENSE = "Expense"
    REFUND = "Refund"
    TRANSFER_IN = "Transfer In"
    TRANSFER_OUT = "Transfer Out"


class CategoryType(StrEnum):
    INCOME = "Income"
    EXPENSE = "Expense"
    REFUND = "Refund"


class Wallet(Base):
    __tablename__ = "wallets"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    # balance = TOTAL uang fisik yang ada di wallet (termasuk yang dikunci untuk tabungan)
    balance: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=Decimal("0.00"))


class Saving(Base):
    __tablename__ = "savings"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    target: Mapped[Optional[Decimal]] = mapped_column(Numeric(15, 2), nullable=True)
    is_locked: Mapped[bool] = mapped_column(Boolean, default=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class SavingAllocation(Base):
    """Mencatat di wallet mana dana sebuah tabungan berada."""
    __tablename__ = "saving_allocations"
    __table_args__ = (
        UniqueConstraint("saving_id", "wallet_id", name="uq_saving_wallet"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    saving_id: Mapped[int] = mapped_column(ForeignKey("savings.id", ondelete="CASCADE"))
    wallet_id: Mapped[int] = mapped_column(ForeignKey("wallets.id"))
    balance: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=Decimal("0.00"))


class Category(Base):
    __tablename__ = "categories"
    __table_args__ = (
        UniqueConstraint("name", "type", "parent_id", name="uq_category_name_type_parent"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), index=True)
    type: Mapped[CategoryType] = mapped_column(Enum(CategoryType), index=True)
    parent_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL"), nullable=True
    )


class Transaction(Base):
    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    wallet_id: Mapped[int] = mapped_column(ForeignKey("wallets.id"))
    category_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("categories.id"), nullable=True
    )
    type: Mapped[TransactionType] = mapped_column(Enum(TransactionType))
    amount: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    name: Mapped[str] = mapped_column(String(100))
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    rating: Mapped[Optional[int]] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class AiAuditLog(Base):
    __tablename__ = "ai_audit_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    mode: Mapped[str] = mapped_column(String(20))
    model_used: Mapped[str] = mapped_column(String(60))
    prompt: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    response: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

class DebtType(StrEnum):
    DEBT = "Debt"              # Hutang (kewajiban kita ke orang lain)
    RECEIVABLE = "Receivable"  # Piutang / Titip barang / Talangan


class DebtStatus(StrEnum):
    PENDING = "Pending"
    PAID = "Paid"


class Contact(Base):
    __tablename__ = "contacts"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Debt(Base):
    __tablename__ = "debts"

    id: Mapped[int] = mapped_column(primary_key=True)
    contact_id: Mapped[int] = mapped_column(ForeignKey("contacts.id"), index=True)
    category_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL"), nullable=True
    )
    type: Mapped[DebtType] = mapped_column(Enum(DebtType), index=True)
    item_name: Mapped[str] = mapped_column(String(100))

    # Nominal awal & wallet asal (saat menalangi / menerima pinjaman)
    amount: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    source_wallet_id: Mapped[int] = mapped_column(ForeignKey("wallets.id"))

    # Data saat dilunasi (diisi ketika status -> Paid)
    paid_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(15, 2), nullable=True)
    target_wallet_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("wallets.id"), nullable=True
    )
    # paid_amount - amount (+lebih / -kurang)
    difference: Mapped[Optional[Decimal]] = mapped_column(Numeric(15, 2), nullable=True)

    status: Mapped[DebtStatus] = mapped_column(
        Enum(DebtStatus), default=DebtStatus.PENDING, index=True
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    settled_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )