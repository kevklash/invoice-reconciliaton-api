from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.enums import InvoiceStatus, MatchStatus
from app.domain.exceptions import (
    InvalidMatchStateError,
    MatchNotFoundError,
    TenantNotFoundError,
)
from app.infrastructure.database.models import InvoiceModel, MatchModel
from app.reconciliation.engine import MatchCandidate, ReconciliationEngine
from app.repositories.bank_transaction_repository import BankTransactionRepository
from app.repositories.invoice_repository import InvoiceRepository
from app.repositories.match_repository import MatchRepository
from app.repositories.tenant_repository import TenantRepository


class ReconciliationService:
    def __init__(
        self,
        match_repo: MatchRepository,
        invoice_repo: InvoiceRepository,
        transaction_repo: BankTransactionRepository,
        tenant_repo: TenantRepository,
        reconciliation_engine: ReconciliationEngine,
    ):
        self.match_repo = match_repo
        self.invoice_repo = invoice_repo
        self.transaction_repo = transaction_repo
        self.tenant_repo = tenant_repo
        self.engine = reconciliation_engine

    async def run_reconciliation(
        self,
        session: AsyncSession,
        tenant_id: UUID,
        score_threshold: float = 0.3,
    ) -> list[MatchModel]:
        # Verify tenant exists
        tenant = await self.tenant_repo.get_by_id(session, tenant_id)
        if not tenant:
            raise TenantNotFoundError(str(tenant_id))

        # Delete existing proposed matches
        await self.match_repo.delete_proposed_by_tenant(session, tenant_id)

        # Get unmatched invoices and transactions
        invoices = await self.invoice_repo.get_unmatched_by_tenant(session, tenant_id)
        transactions = await self.transaction_repo.get_unmatched_by_tenant(
            session, tenant_id
        )

        if not invoices or not transactions:
            return []

        # Run reconciliation engine
        candidates = self.engine.find_candidates(invoices, transactions)

        # Filter by threshold and create match records
        matches_to_create = []
        seen_pairs: set[tuple[UUID, UUID]] = set()

        for candidate in candidates:
            if candidate.score < score_threshold:
                continue

            # Avoid duplicate pairs
            pair = (candidate.invoice_id, candidate.transaction_id)
            if pair in seen_pairs:
                continue
            seen_pairs.add(pair)

            match = MatchModel(
                tenant_id=tenant_id,
                invoice_id=candidate.invoice_id,
                bank_transaction_id=candidate.transaction_id,
                score=candidate.score,
                status=MatchStatus.PROPOSED.value,
            )
            matches_to_create.append(match)

        if matches_to_create:
            matches_to_create = await self.match_repo.bulk_create(
                session, matches_to_create
            )

        return matches_to_create

    async def get_match(
        self, session: AsyncSession, tenant_id: UUID, match_id: UUID
    ) -> MatchModel:
        match = await self.match_repo.get_by_id_with_relations(
            session, match_id, tenant_id
        )
        if not match:
            raise MatchNotFoundError(str(match_id))
        return match

    async def list_matches(
        self,
        session: AsyncSession,
        tenant_id: UUID,
        status: str | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> list[MatchModel]:
        return await self.match_repo.list_by_tenant(
            session, tenant_id, status, limit, offset
        )

    async def confirm_match(
        self, session: AsyncSession, tenant_id: UUID, match_id: UUID
    ) -> MatchModel:
        match = await self.match_repo.get_by_id_with_relations(
            session, match_id, tenant_id
        )
        if not match:
            raise MatchNotFoundError(str(match_id))

        if match.status != MatchStatus.PROPOSED.value:
            raise InvalidMatchStateError(
                str(match_id), match.status, "confirm"
            )

        # Check if invoice or transaction already has a confirmed match
        existing_invoice_match = await self.match_repo.get_confirmed_for_invoice(
            session, tenant_id, match.invoice_id
        )
        if existing_invoice_match:
            raise InvalidMatchStateError(
                str(match_id),
                "already matched",
                f"confirm (invoice {match.invoice_id} already has confirmed match)",
            )

        existing_txn_match = await self.match_repo.get_confirmed_for_transaction(
            session, tenant_id, match.bank_transaction_id
        )
        if existing_txn_match:
            raise InvalidMatchStateError(
                str(match_id),
                "already matched",
                f"confirm (transaction {match.bank_transaction_id} already has confirmed match)",
            )

        # Update match status
        match = await self.match_repo.update_status(
            session, match, MatchStatus.CONFIRMED.value
        )

        # Update invoice status
        invoice = await self.invoice_repo.get_by_id(
            session, match.invoice_id, tenant_id
        )
        if invoice:
            await self.invoice_repo.update_status(
                session, invoice, InvoiceStatus.MATCHED.value
            )

        return match

    async def get_or_compute_match(
        self,
        session: AsyncSession,
        tenant_id: UUID,
        invoice_id: UUID,
        transaction_id: UUID,
    ) -> MatchCandidate:
        # Check if match already exists
        existing = await self.match_repo.get_by_invoice_and_transaction(
            session, tenant_id, invoice_id, transaction_id
        )

        if existing:
            return MatchCandidate(
                invoice_id=existing.invoice_id,
                transaction_id=existing.bank_transaction_id,
                score=existing.score,
                score_breakdown={},  # Not stored
            )

        # Compute score on the fly
        invoice = await self.invoice_repo.get_by_id(session, invoice_id, tenant_id)
        transaction = await self.transaction_repo.get_by_id(
            session, transaction_id, tenant_id
        )

        if not invoice or not transaction:
            return MatchCandidate(
                invoice_id=invoice_id,
                transaction_id=transaction_id,
                score=0.0,
                score_breakdown={},
            )

        return self.engine.compute_match(invoice, transaction)
