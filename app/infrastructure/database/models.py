from datetime import date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import ForeignKey, Index, Numeric, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class TenantModel(Base):
    __tablename__ = "tenants"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)

    # Relationships
    vendors: Mapped[list["VendorModel"]] = relationship(
        back_populates="tenant", cascade="all, delete-orphan"
    )
    invoices: Mapped[list["InvoiceModel"]] = relationship(
        back_populates="tenant", cascade="all, delete-orphan"
    )
    bank_transactions: Mapped[list["BankTransactionModel"]] = relationship(
        back_populates="tenant", cascade="all, delete-orphan"
    )
    matches: Mapped[list["MatchModel"]] = relationship(
        back_populates="tenant", cascade="all, delete-orphan"
    )


class VendorModel(Base):
    __tablename__ = "vendors"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenants.id"), index=True)
    name: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)

    # Relationships
    tenant: Mapped["TenantModel"] = relationship(back_populates="vendors")
    invoices: Mapped[list["InvoiceModel"]] = relationship(back_populates="vendor")

    __table_args__ = (Index("ix_vendors_tenant_name", "tenant_id", "name"),)


class InvoiceModel(Base):
    __tablename__ = "invoices"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenants.id"), index=True)
    vendor_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("vendors.id"), nullable=True, index=True
    )
    invoice_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    currency: Mapped[str] = mapped_column(String(3), default="USD")
    invoice_date: Mapped[date | None] = mapped_column(nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="open")
    created_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)

    # Relationships
    tenant: Mapped["TenantModel"] = relationship(back_populates="invoices")
    vendor: Mapped["VendorModel | None"] = relationship(back_populates="invoices")
    matches: Mapped[list["MatchModel"]] = relationship(back_populates="invoice")

    __table_args__ = (
        Index("ix_invoices_tenant_status", "tenant_id", "status"),
        Index("ix_invoices_tenant_date", "tenant_id", "invoice_date"),
        Index("ix_invoices_tenant_amount", "tenant_id", "amount"),
    )


class BankTransactionModel(Base):
    __tablename__ = "bank_transactions"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenants.id"), index=True)
    external_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    posted_at: Mapped[datetime] = mapped_column()
    amount: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    currency: Mapped[str] = mapped_column(String(3), default="USD")
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)

    # Relationships
    tenant: Mapped["TenantModel"] = relationship(back_populates="bank_transactions")
    matches: Mapped[list["MatchModel"]] = relationship(
        back_populates="bank_transaction"
    )

    __table_args__ = (
        Index("ix_bank_transactions_tenant_external", "tenant_id", "external_id"),
        Index("ix_bank_transactions_tenant_posted", "tenant_id", "posted_at"),
        Index("ix_bank_transactions_tenant_amount", "tenant_id", "amount"),
    )


class MatchModel(Base):
    __tablename__ = "matches"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenants.id"), index=True)
    invoice_id: Mapped[UUID] = mapped_column(ForeignKey("invoices.id"), index=True)
    bank_transaction_id: Mapped[UUID] = mapped_column(
        ForeignKey("bank_transactions.id"), index=True
    )
    score: Mapped[float] = mapped_column()
    status: Mapped[str] = mapped_column(String(20), default="proposed")
    created_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)

    # Relationships
    tenant: Mapped["TenantModel"] = relationship(back_populates="matches")
    invoice: Mapped["InvoiceModel"] = relationship(back_populates="matches")
    bank_transaction: Mapped["BankTransactionModel"] = relationship(
        back_populates="matches"
    )

    __table_args__ = (
        Index("ix_matches_tenant_status", "tenant_id", "status"),
        Index(
            "ix_matches_invoice_transaction",
            "invoice_id",
            "bank_transaction_id",
            unique=True,
        ),
    )


class IdempotencyRecordModel(Base):
    __tablename__ = "idempotency_records"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenants.id"), index=True)
    idempotency_key: Mapped[str] = mapped_column(String(255))
    request_hash: Mapped[str] = mapped_column(String(64))
    response_data: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)

    __table_args__ = (
        Index(
            "ix_idempotency_tenant_key", "tenant_id", "idempotency_key", unique=True
        ),
    )
