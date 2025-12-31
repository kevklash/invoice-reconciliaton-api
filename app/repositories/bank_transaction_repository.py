from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database.models import BankTransactionModel
from app.repositories.base import BaseRepository


@dataclass
class BankTransactionFilters:
    date_from: datetime | None = None
    date_to: datetime | None = None
    amount_min: Decimal | None = None
    amount_max: Decimal | None = None


class BankTransactionRepository(BaseRepository[BankTransactionModel]):
    def __init__(self):
        super().__init__(BankTransactionModel)

    async def list_by_tenant(
        self,
        session: AsyncSession,
        tenant_id: UUID,
        filters: BankTransactionFilters | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> list[BankTransactionModel]:
        query = select(self.model).where(self.model.tenant_id == tenant_id)

        if filters:
            if filters.date_from:
                query = query.where(self.model.posted_at >= filters.date_from)
            if filters.date_to:
                query = query.where(self.model.posted_at <= filters.date_to)
            if filters.amount_min is not None:
                query = query.where(self.model.amount >= filters.amount_min)
            if filters.amount_max is not None:
                query = query.where(self.model.amount <= filters.amount_max)

        query = query.order_by(self.model.posted_at.desc())

        if offset:
            query = query.offset(offset)
        if limit:
            query = query.limit(limit)

        result = await session.execute(query)
        return list(result.scalars().all())

    async def get_by_external_id(
        self, session: AsyncSession, tenant_id: UUID, external_id: str
    ) -> BankTransactionModel | None:
        query = (
            select(self.model)
            .where(self.model.tenant_id == tenant_id)
            .where(self.model.external_id == external_id)
        )
        result = await session.execute(query)
        return result.scalar_one_or_none()

    async def get_unmatched_by_tenant(
        self, session: AsyncSession, tenant_id: UUID
    ) -> list[BankTransactionModel]:
        from sqlalchemy import exists, not_

        from app.infrastructure.database.models import MatchModel

        # Get transactions that don't have a confirmed match
        confirmed_match_exists = exists(
            select(MatchModel.id).where(
                MatchModel.bank_transaction_id == self.model.id,
                MatchModel.status == "confirmed",
            )
        )

        query = (
            select(self.model)
            .where(self.model.tenant_id == tenant_id)
            .where(not_(confirmed_match_exists))
            .order_by(self.model.posted_at.desc())
        )
        result = await session.execute(query)
        return list(result.scalars().all())

    async def bulk_create(
        self, session: AsyncSession, transactions: list[BankTransactionModel]
    ) -> list[BankTransactionModel]:
        session.add_all(transactions)
        await session.flush()
        for txn in transactions:
            await session.refresh(txn)
        return transactions
