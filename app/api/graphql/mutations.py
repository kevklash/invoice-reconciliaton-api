from uuid import UUID

import strawberry
from strawberry.types import Info

from app.api.graphql.types import (
    BankTransaction,
    BankTransactionInput,
    ImportResult,
    Invoice,
    InvoiceInput,
    Match,
    ReconcileInput,
    ReconcileResult,
    Tenant,
    TenantInput,
)


@strawberry.type
class Mutation:
    @strawberry.mutation
    async def create_tenant(self, info: Info, input: TenantInput) -> Tenant:
        """Create a new tenant."""
        context = info.context
        session = context["session"]
        service = context["tenant_service"]

        tenant = await service.create_tenant(session, input.name)
        return Tenant(
            id=tenant.id,
            name=tenant.name,
            created_at=tenant.created_at,
        )

    @strawberry.mutation
    async def create_invoice(
        self, info: Info, tenant_id: UUID, input: InvoiceInput
    ) -> Invoice:
        """Create a new invoice."""
        context = info.context
        session = context["session"]
        service = context["invoice_service"]

        from app.services.invoice_service import CreateInvoiceDTO

        dto = CreateInvoiceDTO(
            amount=input.amount,
            vendor_id=input.vendor_id,
            invoice_number=input.invoice_number,
            currency=input.currency,
            invoice_date=input.invoice_date,
            description=input.description,
        )

        invoice = await service.create_invoice(session, tenant_id, dto)
        return Invoice(
            id=invoice.id,
            tenant_id=invoice.tenant_id,
            vendor_id=invoice.vendor_id,
            invoice_number=invoice.invoice_number,
            amount=invoice.amount,
            currency=invoice.currency,
            invoice_date=invoice.invoice_date,
            description=invoice.description,
            status=invoice.status,
            created_at=invoice.created_at,
        )

    @strawberry.mutation
    async def delete_invoice(
        self, info: Info, tenant_id: UUID, invoice_id: UUID
    ) -> bool:
        """Delete an invoice."""
        context = info.context
        session = context["session"]
        service = context["invoice_service"]

        try:
            await service.delete_invoice(session, tenant_id, invoice_id)
            return True
        except Exception:
            return False

    @strawberry.mutation
    async def import_bank_transactions(
        self,
        info: Info,
        tenant_id: UUID,
        transactions: list[BankTransactionInput],
        idempotency_key: str,
    ) -> ImportResult:
        """Import bank transactions with idempotency."""
        context = info.context
        session = context["session"]
        service = context["bank_transaction_service"]

        from app.services.bank_transaction_service import CreateBankTransactionDTO

        transactions_dto = [
            CreateBankTransactionDTO(
                posted_at=t.posted_at,
                amount=t.amount,
                external_id=t.external_id,
                currency=t.currency,
                description=t.description,
            )
            for t in transactions
        ]

        result = await service.import_transactions(
            session, tenant_id, transactions_dto, idempotency_key
        )

        return ImportResult(
            created=result.created,
            skipped=result.skipped,
            transactions=[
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
                for t in result.transactions
            ],
        )

    @strawberry.mutation
    async def reconcile(
        self,
        info: Info,
        tenant_id: UUID,
        input: ReconcileInput | None = None,
    ) -> ReconcileResult:
        """Run reconciliation for a tenant."""
        context = info.context
        session = context["session"]
        service = context["reconciliation_service"]

        score_threshold = input.score_threshold if input else 0.3

        matches = await service.run_reconciliation(
            session, tenant_id, score_threshold
        )

        return ReconcileResult(
            matches=[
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
            ],
            total_candidates=len(matches),
        )

    @strawberry.mutation
    async def confirm_match(
        self, info: Info, tenant_id: UUID, match_id: UUID
    ) -> Match:
        """Confirm a proposed match."""
        context = info.context
        session = context["session"]
        service = context["reconciliation_service"]

        match = await service.confirm_match(session, tenant_id, match_id)

        return Match(
            id=match.id,
            tenant_id=match.tenant_id,
            invoice_id=match.invoice_id,
            bank_transaction_id=match.bank_transaction_id,
            score=match.score,
            status=match.status,
            created_at=match.created_at,
        )
