from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.exceptions import TenantNotFoundError
from app.infrastructure.database.models import TenantModel
from app.repositories.tenant_repository import TenantRepository


class TenantService:
    def __init__(self, tenant_repo: TenantRepository):
        self.tenant_repo = tenant_repo

    async def create_tenant(self, session: AsyncSession, name: str) -> TenantModel:
        tenant = TenantModel(name=name)
        return await self.tenant_repo.create(session, tenant)

    async def get_tenant(self, session: AsyncSession, tenant_id: UUID) -> TenantModel:
        tenant = await self.tenant_repo.get_by_id(session, tenant_id)
        if not tenant:
            raise TenantNotFoundError(str(tenant_id))
        return tenant

    async def list_tenants(self, session: AsyncSession) -> list[TenantModel]:
        return await self.tenant_repo.list_all(session)

    async def tenant_exists(self, session: AsyncSession, tenant_id: UUID) -> bool:
        tenant = await self.tenant_repo.get_by_id(session, tenant_id)
        return tenant is not None
