from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database.models import VendorModel
from app.repositories.base import BaseRepository


class VendorRepository(BaseRepository[VendorModel]):
    def __init__(self):
        super().__init__(VendorModel)

    async def list_by_tenant(
        self, session: AsyncSession, tenant_id: UUID
    ) -> list[VendorModel]:
        query = (
            select(self.model)
            .where(self.model.tenant_id == tenant_id)
            .order_by(self.model.name)
        )
        result = await session.execute(query)
        return list(result.scalars().all())

    async def get_by_name(
        self, session: AsyncSession, tenant_id: UUID, name: str
    ) -> VendorModel | None:
        query = (
            select(self.model)
            .where(self.model.tenant_id == tenant_id)
            .where(self.model.name == name)
        )
        result = await session.execute(query)
        return result.scalar_one_or_none()
