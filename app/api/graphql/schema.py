import strawberry
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from strawberry.fastapi import GraphQLRouter

from app.api.dependencies import (
    get_ai_explanation_service,
    get_bank_transaction_service,
    get_db_session,
    get_invoice_service,
    get_reconciliation_service,
    get_tenant_service,
)
from app.api.graphql.mutations import Mutation
from app.api.graphql.queries import Query
from app.services.ai_explanation_service import AIExplanationService
from app.services.bank_transaction_service import BankTransactionService
from app.services.invoice_service import InvoiceService
from app.services.reconciliation_service import ReconciliationService
from app.services.tenant_service import TenantService


async def get_context(
    session: AsyncSession = Depends(get_db_session),
    tenant_service: TenantService = Depends(get_tenant_service),
    invoice_service: InvoiceService = Depends(get_invoice_service),
    bank_transaction_service: BankTransactionService = Depends(get_bank_transaction_service),
    reconciliation_service: ReconciliationService = Depends(get_reconciliation_service),
    ai_explanation_service: AIExplanationService = Depends(get_ai_explanation_service),
):
    """Create the GraphQL context with services via FastAPI dependency injection."""
    return {
        "session": session,
        "tenant_service": tenant_service,
        "invoice_service": invoice_service,
        "bank_transaction_service": bank_transaction_service,
        "reconciliation_service": reconciliation_service,
        "ai_explanation_service": ai_explanation_service,
    }


schema = strawberry.Schema(query=Query, mutation=Mutation)

graphql_router = GraphQLRouter(schema, context_getter=get_context)
