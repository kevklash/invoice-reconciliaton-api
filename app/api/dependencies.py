from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.infrastructure.ai.base import AIClient
from app.infrastructure.ai.openai_client import OpenAIClient
from app.infrastructure.database.session import get_session
from app.reconciliation.engine import ReconciliationEngine
from app.reconciliation.strategies.amount_strategy import (
    AmountToleranceStrategy,
    ExactAmountStrategy,
)
from app.reconciliation.strategies.date_strategy import DateProximityStrategy
from app.reconciliation.strategies.text_strategy import TextSimilarityStrategy
from app.repositories.bank_transaction_repository import BankTransactionRepository
from app.repositories.idempotency_repository import IdempotencyRepository
from app.repositories.invoice_repository import InvoiceRepository
from app.repositories.match_repository import MatchRepository
from app.repositories.tenant_repository import TenantRepository
from app.repositories.vendor_repository import VendorRepository
from app.services.ai_explanation_service import AIExplanationService
from app.services.bank_transaction_service import BankTransactionService
from app.services.invoice_service import InvoiceService
from app.services.reconciliation_service import ReconciliationService
from app.services.tenant_service import TenantService


# --- Repositories ---
def get_tenant_repository() -> TenantRepository:
    return TenantRepository()


def get_vendor_repository() -> VendorRepository:
    return VendorRepository()


def get_invoice_repository() -> InvoiceRepository:
    return InvoiceRepository()


def get_bank_transaction_repository() -> BankTransactionRepository:
    return BankTransactionRepository()


def get_match_repository() -> MatchRepository:
    return MatchRepository()


def get_idempotency_repository() -> IdempotencyRepository:
    return IdempotencyRepository()


# --- Reconciliation Engine ---
def get_reconciliation_engine() -> ReconciliationEngine:
    strategies = [
        ExactAmountStrategy(),
        AmountToleranceStrategy(
            tolerance_percent=settings.reconciliation_amount_tolerance_percent
        ),
        DateProximityStrategy(
            ideal_days=settings.reconciliation_date_tolerance_days
        ),
        TextSimilarityStrategy(),
    ]
    return ReconciliationEngine(strategies)


# --- AI Client ---
def get_ai_client() -> AIClient | None:
    if settings.openai_api_key:
        return OpenAIClient(
            api_key=settings.openai_api_key,
            model=settings.openai_model,
            timeout=settings.openai_timeout,
        )
    return None


# --- Services ---
def get_tenant_service() -> TenantService:
    return TenantService(get_tenant_repository())


def get_invoice_service() -> InvoiceService:
    return InvoiceService(
        get_invoice_repository(),
        get_tenant_repository(),
        get_vendor_repository(),
    )


def get_bank_transaction_service() -> BankTransactionService:
    return BankTransactionService(
        get_bank_transaction_repository(),
        get_tenant_repository(),
        get_idempotency_repository(),
    )


def get_reconciliation_service() -> ReconciliationService:
    return ReconciliationService(
        get_match_repository(),
        get_invoice_repository(),
        get_bank_transaction_repository(),
        get_tenant_repository(),
        get_reconciliation_engine(),
    )


def get_ai_explanation_service() -> AIExplanationService:
    return AIExplanationService(
        get_invoice_repository(),
        get_bank_transaction_repository(),
        get_reconciliation_engine(),
        get_ai_client(),
    )


# --- Database Session ---
async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    async for session in get_session():
        yield session
