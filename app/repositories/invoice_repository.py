from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database.models import InvoiceModel
from app.repositories.base import BaseRepository


@dataclass
class InvoiceFilters:
    status: str | None = None
    vendor_id: UUID | None = None
    date_from: date | None = None
    date_to: date | None = None
    amount_min: Decimal | None = None
    amount_max: Decimal | None = None


class InvoiceRepository(BaseRepository[InvoiceModel]):
    def __init__(self):
        super().__init__(InvoiceModel)

    async def list_by_tenant(
        self,
        session: AsyncSession,
        tenant_id: UUID,
        filters: InvoiceFilters | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> list[InvoiceModel]:
        query = select(self.model).where(self.model.tenant_id == tenant_id)

        if filters:
            if filters.status:
                query = query.where(self.model.status == filters.status)
            if filters.vendor_id:
                query = query.where(self.model.vendor_id == filters.vendor_id)
            if filters.date_from:
                query = query.where(self.model.invoice_date >= filters.date_from)
            if filters.date_to:
                query = query.where(self.model.invoice_date <= filters.date_to)
            if filters.amount_min is not None:
                query = query.where(self.model.amount >= filters.amount_min)
            if filters.amount_max is not None:
                query = query.where(self.model.amount <= filters.amount_max)

        query = query.order_by(self.model.created_at.desc())

        if offset:
            query = query.offset(offset)
        if limit:
            query = query.limit(limit)

        result = await session.execute(query)
        return list(result.scalars().all())

    async def count_by_tenant(
        self,
        session: AsyncSession,
        tenant_id: UUID,
        filters: InvoiceFilters | None = None,
    ) -> int:
        from sqlalchemy import func

        query = select(func.count()).select_from(self.model).where(
            self.model.tenant_id == tenant_id
        )

        if filters:
            if filters.status:
                query = query.where(self.model.status == filters.status)
            if filters.vendor_id:
                query = query.where(self.model.vendor_id == filters.vendor_id)
            if filters.date_from:
                query = query.where(self.model.invoice_date >= filters.date_from)
            if filters.date_to:
                query = query.where(self.model.invoice_date <= filters.date_to)
            if filters.amount_min is not None:
                query = query.where(self.model.amount >= filters.amount_min)
            if filters.amount_max is not None:
                query = query.where(self.model.amount <= filters.amount_max)

        result = await session.execute(query)
        return result.scalar_one()

    async def get_unmatched_by_tenant(
        self, session: AsyncSession, tenant_id: UUID
    ) -> list[InvoiceModel]:
        query = (
            select(self.model)
            .where(self.model.tenant_id == tenant_id)
            .where(self.model.status == "open")
            .order_by(self.model.created_at.desc())
        )
        result = await session.execute(query)
        return list(result.scalars().all())

    async def update_status(
        self, session: AsyncSession, invoice: InvoiceModel, status: str
    ) -> InvoiceModel:
        invoice.status = status
        await session.flush()
        await session.refresh(invoice)
        return invoice
