from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.enums import InvoiceStatus
from app.domain.exceptions import InvoiceNotFoundError, TenantNotFoundError, VendorNotFoundError
from app.infrastructure.database.models import InvoiceModel
from app.repositories.invoice_repository import InvoiceFilters, InvoiceRepository
from app.repositories.tenant_repository import TenantRepository
from app.repositories.vendor_repository import VendorRepository


@dataclass
class CreateInvoiceDTO:
    amount: Decimal
    vendor_id: UUID | None = None
    invoice_number: str | None = None
    currency: str = "USD"
    invoice_date: date | None = None
    description: str | None = None


class InvoiceService:
    def __init__(
        self,
        invoice_repo: InvoiceRepository,
        tenant_repo: TenantRepository,
        vendor_repo: VendorRepository,
    ):
        self.invoice_repo = invoice_repo
        self.tenant_repo = tenant_repo
        self.vendor_repo = vendor_repo

    async def create_invoice(
        self, session: AsyncSession, tenant_id: UUID, data: CreateInvoiceDTO
    ) -> InvoiceModel:
        # Verify tenant exists
        tenant = await self.tenant_repo.get_by_id(session, tenant_id)
        if not tenant:
            raise TenantNotFoundError(str(tenant_id))

        # Verify vendor exists if provided
        if data.vendor_id:
            vendor = await self.vendor_repo.get_by_id(session, data.vendor_id, tenant_id)
            if not vendor:
                raise VendorNotFoundError(str(data.vendor_id))

        invoice = InvoiceModel(
            tenant_id=tenant_id,
            vendor_id=data.vendor_id,
            invoice_number=data.invoice_number,
            amount=data.amount,
            currency=data.currency,
            invoice_date=data.invoice_date,
            description=data.description,
            status=InvoiceStatus.OPEN.value,
        )
        return await self.invoice_repo.create(session, invoice)

    async def get_invoice(
        self, session: AsyncSession, tenant_id: UUID, invoice_id: UUID
    ) -> InvoiceModel:
        invoice = await self.invoice_repo.get_by_id(session, invoice_id, tenant_id)
        if not invoice:
            raise InvoiceNotFoundError(str(invoice_id))
        return invoice

    async def list_invoices(
        self,
        session: AsyncSession,
        tenant_id: UUID,
        filters: InvoiceFilters | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> list[InvoiceModel]:
        return await self.invoice_repo.list_by_tenant(
            session, tenant_id, filters, limit, offset
        )

    async def count_invoices(
        self,
        session: AsyncSession,
        tenant_id: UUID,
        filters: InvoiceFilters | None = None,
    ) -> int:
        return await self.invoice_repo.count_by_tenant(session, tenant_id, filters)

    async def delete_invoice(
        self, session: AsyncSession, tenant_id: UUID, invoice_id: UUID
    ) -> None:
        invoice = await self.invoice_repo.get_by_id(session, invoice_id, tenant_id)
        if not invoice:
            raise InvoiceNotFoundError(str(invoice_id))
        await self.invoice_repo.delete(session, invoice)

    async def update_status(
        self, session: AsyncSession, invoice: InvoiceModel, status: InvoiceStatus
    ) -> InvoiceModel:
        return await self.invoice_repo.update_status(session, invoice, status.value)
