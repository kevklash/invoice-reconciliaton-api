from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.infrastructure.database.models import MatchModel
from app.repositories.base import BaseRepository


class MatchRepository(BaseRepository[MatchModel]):
    def __init__(self):
        super().__init__(MatchModel)

    async def get_by_id_with_relations(
        self, session: AsyncSession, id: UUID, tenant_id: UUID
    ) -> MatchModel | None:
        query = (
            select(self.model)
            .where(self.model.id == id)
            .where(self.model.tenant_id == tenant_id)
            .options(joinedload(MatchModel.invoice), joinedload(MatchModel.bank_transaction))
        )
        result = await session.execute(query)
        return result.scalar_one_or_none()

    async def list_by_tenant(
        self,
        session: AsyncSession,
        tenant_id: UUID,
        status: str | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> list[MatchModel]:
        query = select(self.model).where(self.model.tenant_id == tenant_id)

        if status:
            query = query.where(self.model.status == status)

        query = query.order_by(self.model.score.desc())

        if offset:
            query = query.offset(offset)
        if limit:
            query = query.limit(limit)

        result = await session.execute(query)
        return list(result.scalars().all())

    async def get_by_invoice_and_transaction(
        self,
        session: AsyncSession,
        tenant_id: UUID,
        invoice_id: UUID,
        bank_transaction_id: UUID,
    ) -> MatchModel | None:
        query = (
            select(self.model)
            .where(self.model.tenant_id == tenant_id)
            .where(self.model.invoice_id == invoice_id)
            .where(self.model.bank_transaction_id == bank_transaction_id)
        )
        result = await session.execute(query)
        return result.scalar_one_or_none()

    async def get_confirmed_for_invoice(
        self, session: AsyncSession, tenant_id: UUID, invoice_id: UUID
    ) -> MatchModel | None:
        query = (
            select(self.model)
            .where(self.model.tenant_id == tenant_id)
            .where(self.model.invoice_id == invoice_id)
            .where(self.model.status == "confirmed")
        )
        result = await session.execute(query)
        return result.scalar_one_or_none()

    async def get_confirmed_for_transaction(
        self, session: AsyncSession, tenant_id: UUID, bank_transaction_id: UUID
    ) -> MatchModel | None:
        query = (
            select(self.model)
            .where(self.model.tenant_id == tenant_id)
            .where(self.model.bank_transaction_id == bank_transaction_id)
            .where(self.model.status == "confirmed")
        )
        result = await session.execute(query)
        return result.scalar_one_or_none()

    async def update_status(
        self, session: AsyncSession, match: MatchModel, status: str
    ) -> MatchModel:
        match.status = status
        await session.flush()
        await session.refresh(match)
        return match

    async def bulk_create(
        self, session: AsyncSession, matches: list[MatchModel]
    ) -> list[MatchModel]:
        session.add_all(matches)
        await session.flush()
        for match in matches:
            await session.refresh(match)
        return matches

    async def delete_proposed_by_tenant(
        self, session: AsyncSession, tenant_id: UUID
    ) -> int:
        from sqlalchemy import delete

        stmt = (
            delete(self.model)
            .where(self.model.tenant_id == tenant_id)
            .where(self.model.status == "proposed")
        )
        result = await session.execute(stmt)
        return result.rowcount
