from datetime import date
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_db_session, get_invoice_service
from app.api.rest.schemas import InvoiceCreate, InvoiceListResponse, InvoiceResponse
from app.domain.exceptions import (
    InvoiceNotFoundError,
    TenantNotFoundError,
    VendorNotFoundError,
)
from app.repositories.invoice_repository import InvoiceFilters
from app.services.invoice_service import CreateInvoiceDTO, InvoiceService

router = APIRouter(prefix="/tenants/{tenant_id}/invoices", tags=["invoices"])


def _parse_uuid(value: str, name: str) -> UUID:
    try:
        return UUID(value)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid {name} format",
        )


@router.post("", response_model=InvoiceResponse, status_code=status.HTTP_201_CREATED)
async def create_invoice(
    tenant_id: str,
    data: InvoiceCreate,
    session: AsyncSession = Depends(get_db_session),
    service: InvoiceService = Depends(get_invoice_service),
) -> InvoiceResponse:
    """Create a new invoice for a tenant."""
    tenant_uuid = _parse_uuid(tenant_id, "tenant_id")

    dto = CreateInvoiceDTO(
        amount=data.amount,
        vendor_id=data.vendor_id,
        invoice_number=data.invoice_number,
        currency=data.currency,
        invoice_date=data.invoice_date,
        description=data.description,
    )

    try:
        invoice = await service.create_invoice(session, tenant_uuid, dto)
        return InvoiceResponse.model_validate(invoice)
    except TenantNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except VendorNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("", response_model=InvoiceListResponse)
async def list_invoices(
    tenant_id: str,
    status_filter: str | None = Query(None, alias="status"),
    vendor_id: UUID | None = Query(None),
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    amount_min: Decimal | None = Query(None),
    amount_max: Decimal | None = Query(None),
    limit: int | None = Query(None, ge=1, le=100),
    offset: int | None = Query(None, ge=0),
    session: AsyncSession = Depends(get_db_session),
    service: InvoiceService = Depends(get_invoice_service),
) -> InvoiceListResponse:
    """List invoices for a tenant with optional filters."""
    tenant_uuid = _parse_uuid(tenant_id, "tenant_id")

    filters = InvoiceFilters(
        status=status_filter,
        vendor_id=vendor_id,
        date_from=date_from,
        date_to=date_to,
        amount_min=amount_min,
        amount_max=amount_max,
    )

    invoices = await service.list_invoices(session, tenant_uuid, filters, limit, offset)
    total = await service.count_invoices(session, tenant_uuid, filters)

    return InvoiceListResponse(
        items=[InvoiceResponse.model_validate(i) for i in invoices],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{invoice_id}", response_model=InvoiceResponse)
async def get_invoice(
    tenant_id: str,
    invoice_id: str,
    session: AsyncSession = Depends(get_db_session),
    service: InvoiceService = Depends(get_invoice_service),
) -> InvoiceResponse:
    """Get a specific invoice."""
    tenant_uuid = _parse_uuid(tenant_id, "tenant_id")
    invoice_uuid = _parse_uuid(invoice_id, "invoice_id")

    try:
        invoice = await service.get_invoice(session, tenant_uuid, invoice_uuid)
        return InvoiceResponse.model_validate(invoice)
    except InvoiceNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.delete("/{invoice_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_invoice(
    tenant_id: str,
    invoice_id: str,
    session: AsyncSession = Depends(get_db_session),
    service: InvoiceService = Depends(get_invoice_service),
) -> None:
    """Delete an invoice."""
    tenant_uuid = _parse_uuid(tenant_id, "tenant_id")
    invoice_uuid = _parse_uuid(invoice_id, "invoice_id")

    try:
        await service.delete_invoice(session, tenant_uuid, invoice_uuid)
    except InvoiceNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
