import weaviate
from weaviate.classes.tenants import Tenant, TenantActivityStatus

from app.core.logging import get_logger
from app.services.weaviate_client import get_weaviate_client
from app.services.weaviate_init import COLLECTION_NAME

logger = get_logger(__name__)


def _tenant_name(org_id: str) -> str:
    """Стандарт именования тенантов по всему проекту: org_{uuid}"""
    return f"org_{org_id}"


def create_tenant(org_id: str, client: weaviate.WeaviateClient | None = None) -> None:
    """Создаёт тенант Weaviate при регистрации организации."""
    if client is None:
        client = get_weaviate_client()
    collection = client.collections.get(COLLECTION_NAME)
    tenant_name = _tenant_name(org_id)
    collection.tenants.create([
        Tenant(name=tenant_name, activity_status=TenantActivityStatus.ACTIVE)
    ])
    logger.info("Tenant created", tenant=tenant_name)


def deactivate_tenant(org_id: str, client: weaviate.WeaviateClient | None = None) -> None:
    """Переводит тенант в Inactive (данные на SSD, ~сотни мс реактивации)."""
    if client is None:
        client = get_weaviate_client()
    collection = client.collections.get(COLLECTION_NAME)
    tenant_name = _tenant_name(org_id)
    collection.tenants.update([
        Tenant(name=tenant_name, activity_status=TenantActivityStatus.INACTIVE)
    ])
    logger.info("Tenant deactivated", tenant=tenant_name)


def activate_tenant(org_id: str, client: weaviate.WeaviateClient | None = None) -> None:
    """Активирует тенант (переводит обратно в ACTIVE)."""
    if client is None:
        client = get_weaviate_client()
    collection = client.collections.get(COLLECTION_NAME)
    tenant_name = _tenant_name(org_id)
    collection.tenants.update([
        Tenant(name=tenant_name, activity_status=TenantActivityStatus.ACTIVE)
    ])
    logger.info("Tenant activated", tenant=tenant_name)


def offload_tenant(org_id: str, client: weaviate.WeaviateClient | None = None) -> None:
    """
    Переводит тенант в Offloaded (данные в S3).
    Используется для enterprise плана при отсутствии активности > 30 дней.
    """
    if client is None:
        client = get_weaviate_client()
    collection = client.collections.get(COLLECTION_NAME)
    tenant_name = _tenant_name(org_id)
    collection.tenants.update([
        Tenant(name=tenant_name, activity_status=TenantActivityStatus.OFFLOADED)
    ])
    logger.info("Tenant offloaded", tenant=tenant_name)


def delete_tenant(org_id: str, client: weaviate.WeaviateClient | None = None) -> None:
    """Удаляет тенант и все его данные (при удалении организации)."""
    if client is None:
        client = get_weaviate_client()
    collection = client.collections.get(COLLECTION_NAME)
    tenant_name = _tenant_name(org_id)
    collection.tenants.remove([tenant_name])
    logger.info("Tenant deleted", tenant=tenant_name)


def get_tenant_status(org_id: str, client: weaviate.WeaviateClient | None = None) -> str | None:
    """Возвращает текущий статус тенанта или None если не найден."""
    if client is None:
        client = get_weaviate_client()
    collection = client.collections.get(COLLECTION_NAME)
    tenant_name = _tenant_name(org_id)
    tenants = collection.tenants.get_by_names([tenant_name])
    if tenant_name in tenants:
        return tenants[tenant_name].activity_status.value
    return None
