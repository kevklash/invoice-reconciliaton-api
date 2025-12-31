from uuid import UUID

import strawberry
from strawberry.types import Info

from app.api.graphql.types import (
    BankTransaction,
    BankTransactionConnection,
    BankTransactionFiltersInput,
    Explanation,
    Invoice,
    InvoiceConnection,
    InvoiceFiltersInput,
    Match,
    PaginationInput,
    Tenant,
)


@strawberry.type
class Query:
    @strawberry.field
    async def tenants(self, info: Info) -> list[Tenant]:
        """List all tenants."""
        context = info.context
        session = context["session"]
        service = context["tenant_service"]

        tenants = await service.list_tenants(session)
        return [
            Tenant(
                id=t.id,
                name=t.name,
                created_at=t.created_at,
            )
            for t in tenants
        ]

    @strawberry.field
    async def tenant(self, info: Info, tenant_id: UUID) -> Tenant | None:
        """Get a specific tenant."""
        context = info.context
        session = context["session"]
        service = context["tenant_service"]

        try:
            t = await service.get_tenant(session, tenant_id)
            return Tenant(id=t.id, name=t.name, created_at=t.created_at)
        except Exception:
            return None

    @strawberry.field
    async def invoices(
        self,
        info: Info,
        tenant_id: UUID,
        filters: InvoiceFiltersInput | None = None,
        pagination: PaginationInput | None = None,
    ) -> InvoiceConnection:
        """List invoices for a tenant with optional filters."""
        context = info.context
        session = context["session"]
        service = context["invoice_service"]

        from app.repositories.invoice_repository import InvoiceFilters

        invoice_filters = None
        if filters:
            invoice_filters = InvoiceFilters(
                status=filters.status,
                vendor_id=filters.vendor_id,
                date_from=filters.date_from,
                date_to=filters.date_to,
                amount_min=filters.amount_min,
                amount_max=filters.amount_max,
            )

        limit = pagination.limit if pagination else None
        offset = pagination.offset if pagination else None

        invoices = await service.list_invoices(
            session, tenant_id, invoice_filters, limit, offset
        )
        total = await service.count_invoices(session, tenant_id, invoice_filters)

        return InvoiceConnection(
            items=[
                Invoice(
                    id=i.id,
                    tenant_id=i.tenant_id,
                    vendor_id=i.vendor_id,
                    invoice_number=i.invoice_number,
                    amount=i.amount,
                    currency=i.currency,
                    invoice_date=i.invoice_date,
                    description=i.description,
                    status=i.status,
                    created_at=i.created_at,
                )
                for i in invoices
            ],
            total=total,
        )

    @strawberry.field
    async def bank_transactions(
        self,
        info: Info,
        tenant_id: UUID,
        filters: BankTransactionFiltersInput | None = None,
        pagination: PaginationInput | None = None,
    ) -> BankTransactionConnection:
        """List bank transactions for a tenant."""
        context = info.context
        session = context["session"]
        service = context["bank_transaction_service"]

        from app.repositories.bank_transaction_repository import BankTransactionFilters

        txn_filters = None
        if filters:
            txn_filters = BankTransactionFilters(
                date_from=filters.date_from,
                date_to=filters.date_to,
                amount_min=filters.amount_min,
                amount_max=filters.amount_max,
            )

        limit = pagination.limit if pagination else None
        offset = pagination.offset if pagination else None

        transactions = await service.list_transactions(
            session, tenant_id, txn_filters, limit, offset
        )

        return BankTransactionConnection(
            items=[
                BankTransaction(
                    id=t.id,
                    tenant_id=t.tenant_id,
                    external_id=t.external_id,
                    posted_at=t.posted_at,
                    amount=t.amount,
                    currency=t.currency,
                    description=t.description,
                    created_at=t.created_at,
                )
                for t in transactions
            ],
            total=len(transactions),  # Simplified for now
        )

    @strawberry.field
    async def match_candidates(
        self,
        info: Info,
        tenant_id: UUID,
        status: str | None = None,
        pagination: PaginationInput | None = None,
    ) -> list[Match]:
        """List match candidates for a tenant."""
        context = info.context
        session = context["session"]
        service = context["reconciliation_service"]

        limit = pagination.limit if pagination else None
        offset = pagination.offset if pagination else None

        matches = await service.list_matches(session, tenant_id, status, limit, offset)

        return [
            Match(
                id=m.id,
                tenant_id=m.tenant_id,
                invoice_id=m.invoice_id,
                bank_transaction_id=m.bank_transaction_id,
                score=m.score,
                status=m.status,
                created_at=m.created_at,
            )
            for m in matches
        ]

    @strawberry.field
    async def explain_reconciliation(
        self,
        info: Info,
        tenant_id: UUID,
        invoice_id: UUID,
        transaction_id: UUID,
    ) -> Explanation:
        """Get AI explanation for a potential match."""
        context = info.context
        session = context["session"]
        ai_service = context["ai_explanation_service"]
        recon_service = context["reconciliation_service"]

        explanation = await ai_service.explain_match(
            session, tenant_id, invoice_id, transaction_id
        )

        match_candidate = await recon_service.get_or_compute_match(
            session, tenant_id, invoice_id, transaction_id
        )

        return Explanation(
            text=explanation.text,
            confidence=explanation.confidence,
            source=explanation.source,
            invoice_id=invoice_id,
            transaction_id=transaction_id,
            score=match_candidate.score,
        )
