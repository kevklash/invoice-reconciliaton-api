from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import (
    get_ai_explanation_service,
    get_db_session,
    get_reconciliation_service,
)
from app.api.rest.schemas import (
    ExplanationResponse,
    MatchResponse,
    ReconcileRequest,
    ReconcileResponse,
)
from app.domain.exceptions import (
    BankTransactionNotFoundError,
    InvoiceNotFoundError,
    InvalidMatchStateError,
    MatchNotFoundError,
    TenantNotFoundError,
)
from app.services.ai_explanation_service import AIExplanationService
from app.services.reconciliation_service import ReconciliationService

router = APIRouter(prefix="/tenants/{tenant_id}", tags=["reconciliation"])


def _parse_uuid(value: str, name: str) -> UUID:
    try:
        return UUID(value)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid {name} format",
        )


@router.post("/reconcile", response_model=ReconcileResponse)
async def run_reconciliation(
    tenant_id: str,
    data: ReconcileRequest | None = None,
    session: AsyncSession = Depends(get_db_session),
    service: ReconciliationService = Depends(get_reconciliation_service),
) -> ReconcileResponse:
    """
    Run reconciliation to find match candidates between invoices and bank transactions.

    This endpoint:
    1. Deletes existing proposed matches for the tenant
    2. Finds all unmatched invoices and transactions
    3. Computes match scores using multiple strategies (amount, date, text similarity)
    4. Returns candidates above the score threshold

    The returned matches are ordered by score (highest first).
    """
    tenant_uuid = _parse_uuid(tenant_id, "tenant_id")
    score_threshold = data.score_threshold if data else 0.3

    try:
        matches = await service.run_reconciliation(
            session, tenant_uuid, score_threshold
        )
        return ReconcileResponse(
            matches=[MatchResponse.model_validate(m) for m in matches],
            total_candidates=len(matches),
        )
    except TenantNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.get("/matches", response_model=list[MatchResponse])
async def list_matches(
    tenant_id: str,
    status_filter: str | None = Query(None, alias="status"),
    limit: int | None = Query(None, ge=1, le=100),
    offset: int | None = Query(None, ge=0),
    session: AsyncSession = Depends(get_db_session),
    service: ReconciliationService = Depends(get_reconciliation_service),
) -> list[MatchResponse]:
    """List matches for a tenant."""
    tenant_uuid = _parse_uuid(tenant_id, "tenant_id")

    matches = await service.list_matches(
        session, tenant_uuid, status_filter, limit, offset
    )
    return [MatchResponse.model_validate(m) for m in matches]


@router.post("/matches/{match_id}/confirm", response_model=MatchResponse)
async def confirm_match(
    tenant_id: str,
    match_id: str,
    session: AsyncSession = Depends(get_db_session),
    service: ReconciliationService = Depends(get_reconciliation_service),
) -> MatchResponse:
    """
    Confirm a proposed match.

    This will:
    1. Update the match status from 'proposed' to 'confirmed'
    2. Update the invoice status to 'matched'

    A match can only be confirmed if:
    - It exists and belongs to the tenant
    - Its current status is 'proposed'
    - Neither the invoice nor transaction already has a confirmed match
    """
    tenant_uuid = _parse_uuid(tenant_id, "tenant_id")
    match_uuid = _parse_uuid(match_id, "match_id")

    try:
        match = await service.confirm_match(session, tenant_uuid, match_uuid)
        return MatchResponse.model_validate(match)
    except MatchNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except InvalidMatchStateError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/reconcile/explain", response_model=ExplanationResponse)
async def explain_reconciliation(
    tenant_id: str,
    invoice_id: UUID = Query(...),
    transaction_id: UUID = Query(...),
    session: AsyncSession = Depends(get_db_session),
    service: AIExplanationService = Depends(get_ai_explanation_service),
    recon_service: ReconciliationService = Depends(get_reconciliation_service),
) -> ExplanationResponse:
    """
    Get an AI-powered explanation of a potential match between an invoice
    and bank transaction.

    If the AI service is unavailable, returns a deterministic fallback explanation.
    """
    tenant_uuid = _parse_uuid(tenant_id, "tenant_id")

    try:
        explanation = await service.explain_match(
            session, tenant_uuid, invoice_id, transaction_id
        )

        # Get the computed score
        match_candidate = await recon_service.get_or_compute_match(
            session, tenant_uuid, invoice_id, transaction_id
        )

        return ExplanationResponse(
            text=explanation.text,
            confidence=explanation.confidence,
            source=explanation.source,
            invoice_id=invoice_id,
            transaction_id=transaction_id,
            score=match_candidate.score,
        )
    except InvoiceNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except BankTransactionNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
