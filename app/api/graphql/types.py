from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

import strawberry


@strawberry.type
class Tenant:
    id: UUID
    name: str
    created_at: datetime


@strawberry.type
class Vendor:
    id: UUID
    tenant_id: UUID
    name: str
    created_at: datetime


@strawberry.type
class Invoice:
    id: UUID
    tenant_id: UUID
    vendor_id: UUID | None
    invoice_number: str | None
    amount: Decimal
    currency: str
    invoice_date: date | None
    description: str | None
    status: str
    created_at: datetime


@strawberry.type
class BankTransaction:
    id: UUID
    tenant_id: UUID
    external_id: str | None
    posted_at: datetime
    amount: Decimal
    currency: str
    description: str | None
    created_at: datetime


@strawberry.type
class Match:
    id: UUID
    tenant_id: UUID
    invoice_id: UUID
    bank_transaction_id: UUID
    score: float
    status: str
    created_at: datetime


@strawberry.type
class Explanation:
    text: str
    confidence: str
    source: str
    invoice_id: UUID
    transaction_id: UUID
    score: float


@strawberry.type
class InvoiceConnection:
    items: list[Invoice]
    total: int


@strawberry.type
class BankTransactionConnection:
    items: list[BankTransaction]
    total: int


@strawberry.type
class ReconcileResult:
    matches: list[Match]
    total_candidates: int


@strawberry.type
class ImportResult:
    created: int
    skipped: int
    transactions: list[BankTransaction]


# Input types
@strawberry.input
class TenantInput:
    name: str


@strawberry.input
class InvoiceInput:
    amount: Decimal
    vendor_id: UUID | None = None
    invoice_number: str | None = None
    currency: str = "USD"
    invoice_date: date | None = None
    description: str | None = None


@strawberry.input
class BankTransactionInput:
    posted_at: datetime
    amount: Decimal
    external_id: str | None = None
    currency: str = "USD"
    description: str | None = None


@strawberry.input
class InvoiceFiltersInput:
    status: str | None = None
    vendor_id: UUID | None = None
    date_from: date | None = None
    date_to: date | None = None
    amount_min: Decimal | None = None
    amount_max: Decimal | None = None


@strawberry.input
class BankTransactionFiltersInput:
    date_from: datetime | None = None
    date_to: datetime | None = None
    amount_min: Decimal | None = None
    amount_max: Decimal | None = None


@strawberry.input
class ReconcileInput:
    score_threshold: float = 0.3


@strawberry.input
class PaginationInput:
    limit: int | None = None
    offset: int | None = None
