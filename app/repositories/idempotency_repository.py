from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database.models import IdempotencyRecordModel
from app.repositories.base import BaseRepository


class IdempotencyRepository(BaseRepository[IdempotencyRecordModel]):
    def __init__(self):
        super().__init__(IdempotencyRecordModel)

    async def get_by_key(
        self, session: AsyncSession, tenant_id: UUID, idempotency_key: str
    ) -> IdempotencyRecordModel | None:
        query = (
            select(self.model)
            .where(self.model.tenant_id == tenant_id)
            .where(self.model.idempotency_key == idempotency_key)
        )
        result = await session.execute(query)
        return result.scalar_one_or_none()
