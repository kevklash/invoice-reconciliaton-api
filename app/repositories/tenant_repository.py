from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database.models import TenantModel
from app.repositories.base import BaseRepository


class TenantRepository(BaseRepository[TenantModel]):
    def __init__(self):
        super().__init__(TenantModel)

    async def get_by_id(
        self, session: AsyncSession, id: UUID, tenant_id: UUID | None = None
    ) -> TenantModel | None:
        query = select(self.model).where(self.model.id == id)
        result = await session.execute(query)
        return result.scalar_one_or_none()

    async def list_all(self, session: AsyncSession) -> list[TenantModel]:
        query = select(self.model).order_by(self.model.created_at.desc())
        result = await session.execute(query)
        return list(result.scalars().all())

    async def get_by_name(
        self, session: AsyncSession, name: str
    ) -> TenantModel | None:
        query = select(self.model).where(self.model.name == name)
        result = await session.execute(query)
        return result.scalar_one_or_none()
