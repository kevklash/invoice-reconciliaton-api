from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


# --- Tenant Schemas ---
class TenantCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)


class TenantResponse(BaseModel):
    id: UUID
    name: str
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Vendor Schemas ---
class VendorCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)


class VendorResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    name: str
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Invoice Schemas ---
class InvoiceCreate(BaseModel):
    amount: Decimal = Field(..., gt=0)
    vendor_id: UUID | None = None
    invoice_number: str | None = Field(None, max_length=100)
    currency: str = Field("USD", pattern=r"^[A-Z]{3}$")
    invoice_date: date | None = None
    description: str | None = None


class InvoiceResponse(BaseModel):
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

    model_config = {"from_attributes": True}


class InvoiceListResponse(BaseModel):
    items: list[InvoiceResponse]
    total: int
    limit: int | None
    offset: int | None


# --- Bank Transaction Schemas ---
class BankTransactionCreate(BaseModel):
    posted_at: datetime
    amount: Decimal
    external_id: str | None = Field(None, max_length=255)
    currency: str = Field("USD", pattern=r"^[A-Z]{3}$")
    description: str | None = None


class BankTransactionResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    external_id: str | None
    posted_at: datetime
    amount: Decimal
    currency: str
    description: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class BankTransactionImportRequest(BaseModel):
    transactions: list[BankTransactionCreate]


class BankTransactionImportResponse(BaseModel):
    created: int
    skipped: int
    transactions: list[BankTransactionResponse]


# --- Match Schemas ---
class MatchResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    invoice_id: UUID
    bank_transaction_id: UUID
    score: float
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class MatchWithDetailsResponse(MatchResponse):
    invoice: InvoiceResponse | None = None
    bank_transaction: BankTransactionResponse | None = None


# --- Reconciliation Schemas ---
class ReconcileRequest(BaseModel):
    score_threshold: float = Field(0.3, ge=0.0, le=1.0)


class ReconcileResponse(BaseModel):
    matches: list[MatchResponse]
    total_candidates: int


# --- AI Explanation Schemas ---
class ExplanationResponse(BaseModel):
    text: str
    confidence: str
    source: str
    invoice_id: UUID
    transaction_id: UUID
    score: float


# --- Error Schemas ---
class ErrorResponse(BaseModel):
    detail: str
