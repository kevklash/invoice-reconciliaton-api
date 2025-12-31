from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.exceptions import BankTransactionNotFoundError, InvoiceNotFoundError
from app.infrastructure.ai.base import AIClient, AIError, Explanation, MatchContext
from app.infrastructure.ai.fallback import FallbackExplainer
from app.reconciliation.engine import ReconciliationEngine
from app.repositories.bank_transaction_repository import BankTransactionRepository
from app.repositories.invoice_repository import InvoiceRepository


class AIExplanationService:
    """Service for generating AI-powered match explanations."""

    def __init__(
        self,
        invoice_repo: InvoiceRepository,
        transaction_repo: BankTransactionRepository,
        reconciliation_engine: ReconciliationEngine,
        ai_client: AIClient | None = None,
    ):
        self.invoice_repo = invoice_repo
        self.transaction_repo = transaction_repo
        self.engine = reconciliation_engine
        self.ai_client = ai_client
        self.fallback = FallbackExplainer()

    async def explain_match(
        self,
        session: AsyncSession,
        tenant_id: UUID,
        invoice_id: UUID,
        transaction_id: UUID,
    ) -> Explanation:
        # Fetch invoice and transaction
        invoice = await self.invoice_repo.get_by_id(session, invoice_id, tenant_id)
        if not invoice:
            raise InvoiceNotFoundError(str(invoice_id))

        transaction = await self.transaction_repo.get_by_id(
            session, transaction_id, tenant_id
        )
        if not transaction:
            raise BankTransactionNotFoundError(str(transaction_id))

        # Compute match score
        match_candidate = self.engine.compute_match(invoice, transaction)

        # Build context
        context = MatchContext(
            invoice_amount=f"{invoice.currency} {invoice.amount}",
            invoice_date=str(invoice.invoice_date) if invoice.invoice_date else None,
            invoice_description=invoice.description,
            invoice_number=invoice.invoice_number,
            transaction_amount=f"{transaction.currency} {transaction.amount}",
            transaction_date=str(transaction.posted_at.date()),
            transaction_description=transaction.description,
            match_score=match_candidate.score,
            score_breakdown=match_candidate.score_breakdown,
        )

        # Try AI client first, fall back to deterministic
        if self.ai_client:
            try:
                return await self.ai_client.generate_explanation(context)
            except AIError:
                pass  # Fall through to fallback

        return self.fallback.generate_explanation(context)
