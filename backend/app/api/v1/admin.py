from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_db, require_admin
from app.models.organization import Organization

router = APIRouter()


@router.get("/tenants")
async def list_tenants(
    admin=Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Статусы всех тенантов Weaviate."""
    from app.services.weaviate_client import get_weaviate_client
    from app.services.weaviate_init import COLLECTION_NAME

    result = await db.execute(select(Organization).where(Organization.is_active == True))
    orgs = result.scalars().all()

    try:
        client = get_weaviate_client()
        collection = client.collections.get(COLLECTION_NAME)
        all_tenants = collection.tenants.get()
    except Exception:
        all_tenants = {}

    tenants_info = []
    for org in orgs:
        tenant_name = f"org_{org.id}"
        status = "UNKNOWN"
        if tenant_name in all_tenants:
            status = all_tenants[tenant_name].activity_status.value

        tenants_info.append({
            "org_id": str(org.id),
            "org_name": org.name,
            "plan": org.plan,
            "status": status,
        })

    return tenants_info


@router.post("/tenants/{org_id}/activate")
async def activate_tenant(
    org_id: str,
    admin=Depends(require_admin),
):
    from app.services.tenant_service import activate_tenant as _activate
    _activate(org_id)
    return {"status": "activated", "org_id": org_id}


@router.post("/tenants/{org_id}/deactivate")
async def deactivate_tenant(
    org_id: str,
    admin=Depends(require_admin),
):
    from app.services.tenant_service import deactivate_tenant as _deactivate
    _deactivate(org_id)
    return {"status": "deactivated", "org_id": org_id}
