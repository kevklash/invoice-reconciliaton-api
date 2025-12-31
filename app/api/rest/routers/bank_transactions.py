from datetime import datetime
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_bank_transaction_service, get_db_session
from app.api.rest.schemas import (
    BankTransactionImportRequest,
    BankTransactionImportResponse,
    BankTransactionResponse,
)
from app.domain.exceptions import IdempotencyConflictError, TenantNotFoundError
from app.repositories.bank_transaction_repository import BankTransactionFilters
from app.services.bank_transaction_service import (
    BankTransactionService,
    CreateBankTransactionDTO,
)

router = APIRouter(prefix="/tenants/{tenant_id}/bank-transactions", tags=["bank-transactions"])


def _parse_uuid(value: str, name: str) -> UUID:
    try:
        return UUID(value)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid {name} format",
        )


@router.post(
    "/import",
    response_model=BankTransactionImportResponse,
    status_code=status.HTTP_201_CREATED,
)
async def import_bank_transactions(
    tenant_id: str,
    data: BankTransactionImportRequest,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    session: AsyncSession = Depends(get_db_session),
    service: BankTransactionService = Depends(get_bank_transaction_service),
) -> BankTransactionImportResponse:
    """
    Import bank transactions in bulk.

    Requires an Idempotency-Key header. If the same key is used with the same
    payload, the cached response is returned. If the same key is used with a
    different payload, a 409 Conflict error is returned.
    """
    tenant_uuid = _parse_uuid(tenant_id, "tenant_id")

    transactions_dto = [
        CreateBankTransactionDTO(
            posted_at=t.posted_at,
            amount=t.amount,
            external_id=t.external_id,
            currency=t.currency,
            description=t.description,
        )
        for t in data.transactions
    ]

    try:
        result = await service.import_transactions(
            session, tenant_uuid, transactions_dto, idempotency_key
        )
        return BankTransactionImportResponse(
            created=result.created,
            skipped=result.skipped,
            transactions=[
                BankTransactionResponse.model_validate(t) for t in result.transactions
            ],
        )
    except TenantNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except IdempotencyConflictError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))


@router.get("", response_model=list[BankTransactionResponse])
async def list_bank_transactions(
    tenant_id: str,
    date_from: datetime | None = Query(None),
    date_to: datetime | None = Query(None),
    amount_min: Decimal | None = Query(None),
    amount_max: Decimal | None = Query(None),
    limit: int | None = Query(None, ge=1, le=100),
    offset: int | None = Query(None, ge=0),
    session: AsyncSession = Depends(get_db_session),
    service: BankTransactionService = Depends(get_bank_transaction_service),
) -> list[BankTransactionResponse]:
    """List bank transactions for a tenant."""
    tenant_uuid = _parse_uuid(tenant_id, "tenant_id")

    filters = BankTransactionFilters(
        date_from=date_from,
        date_to=date_to,
        amount_min=amount_min,
        amount_max=amount_max,
    )

    transactions = await service.list_transactions(
        session, tenant_uuid, filters, limit, offset
    )
    return [BankTransactionResponse.model_validate(t) for t in transactions]
