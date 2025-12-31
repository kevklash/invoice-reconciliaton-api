from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_db_session, get_tenant_service
from app.api.rest.schemas import TenantCreate, TenantResponse
from app.domain.exceptions import TenantNotFoundError
from app.services.tenant_service import TenantService

router = APIRouter(prefix="/tenants", tags=["tenants"])


@router.post("", response_model=TenantResponse, status_code=status.HTTP_201_CREATED)
async def create_tenant(
    data: TenantCreate,
    session: AsyncSession = Depends(get_db_session),
    service: TenantService = Depends(get_tenant_service),
) -> TenantResponse:
    """Create a new tenant."""
    tenant = await service.create_tenant(session, data.name)
    return TenantResponse.model_validate(tenant)


@router.get("", response_model=list[TenantResponse])
async def list_tenants(
    session: AsyncSession = Depends(get_db_session),
    service: TenantService = Depends(get_tenant_service),
) -> list[TenantResponse]:
    """List all tenants."""
    tenants = await service.list_tenants(session)
    return [TenantResponse.model_validate(t) for t in tenants]


@router.get("/{tenant_id}", response_model=TenantResponse)
async def get_tenant(
    tenant_id: str,
    session: AsyncSession = Depends(get_db_session),
    service: TenantService = Depends(get_tenant_service),
) -> TenantResponse:
    """Get a specific tenant."""
    from uuid import UUID

    try:
        tenant_uuid = UUID(tenant_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid tenant ID format",
        )

    try:
        tenant = await service.get_tenant(session, tenant_uuid)
        return TenantResponse.model_validate(tenant)
    except TenantNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )
