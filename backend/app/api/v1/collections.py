from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_db, get_current_user
from app.models.knowledge_base import KnowledgeBase
from app.schemas.collection import KnowledgeBaseCreate, KnowledgeBaseUpdate, KnowledgeBaseResponse

router = APIRouter()


@router.get("/", response_model=list[KnowledgeBaseResponse])
async def list_collections(
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(KnowledgeBase)
        .where(
            KnowledgeBase.organization_id == current_user.organization_id,
            KnowledgeBase.is_active == True,
        )
        .order_by(KnowledgeBase.created_at.desc())
    )
    kbs = result.scalars().all()
    return [KnowledgeBaseResponse(
        id=str(kb.id),
        name=kb.name,
        description=kb.description,
        doc_count=kb.doc_count,
        total_chunks=kb.total_chunks,
        is_active=kb.is_active,
        created_at=kb.created_at,
    ) for kb in kbs]


@router.post("/", response_model=KnowledgeBaseResponse, status_code=status.HTTP_201_CREATED)
async def create_collection(
    data: KnowledgeBaseCreate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Проверить уникальность имени в рамках организации
    existing = await db.execute(
        select(KnowledgeBase).where(
            KnowledgeBase.organization_id == current_user.organization_id,
            KnowledgeBase.name == data.name,
            KnowledgeBase.is_active == True,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Knowledge base with this name already exists")

    kb = KnowledgeBase(
        organization_id=current_user.organization_id,
        name=data.name,
        description=data.description,
        created_by=current_user.id,
    )
    db.add(kb)
    await db.commit()
    await db.refresh(kb)

    return KnowledgeBaseResponse(
        id=str(kb.id),
        name=kb.name,
        description=kb.description,
        doc_count=kb.doc_count,
        total_chunks=kb.total_chunks,
        is_active=kb.is_active,
        created_at=kb.created_at,
    )


@router.get("/{kb_id}", response_model=KnowledgeBaseResponse)
async def get_collection(
    kb_id: str,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    kb = await _get_kb_or_404(kb_id, current_user.organization_id, db)
    return KnowledgeBaseResponse(
        id=str(kb.id), name=kb.name, description=kb.description,
        doc_count=kb.doc_count, total_chunks=kb.total_chunks,
        is_active=kb.is_active, created_at=kb.created_at,
    )


@router.put("/{kb_id}", response_model=KnowledgeBaseResponse)
async def update_collection(
    kb_id: str,
    data: KnowledgeBaseUpdate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    kb = await _get_kb_or_404(kb_id, current_user.organization_id, db)
    if data.name is not None:
        kb.name = data.name
    if data.description is not None:
        kb.description = data.description
    await db.commit()
    await db.refresh(kb)
    return KnowledgeBaseResponse(
        id=str(kb.id), name=kb.name, description=kb.description,
        doc_count=kb.doc_count, total_chunks=kb.total_chunks,
        is_active=kb.is_active, created_at=kb.created_at,
    )


@router.delete("/{kb_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_collection(
    kb_id: str,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    kb = await _get_kb_or_404(kb_id, current_user.organization_id, db)

    # Удалить чанки из Weaviate по фильтру collection_id
    try:
        from app.services.weaviate_client import get_weaviate_client
        from app.services.weaviate_init import COLLECTION_NAME
        from weaviate.classes.query import Filter
        client = get_weaviate_client()
        collection = client.collections.get(COLLECTION_NAME)
        tenant_coll = collection.with_tenant(f"org_{current_user.organization_id}")
        tenant_coll.data.delete_many(
            where=Filter.by_property("collection_id").equal(str(kb.id))
        )
    except Exception as e:
        import structlog
        structlog.get_logger().warning("Failed to delete chunks from Weaviate", error=str(e))

    kb.is_active = False  # Soft delete
    await db.commit()


async def _get_kb_or_404(kb_id: str, org_id, db: AsyncSession) -> KnowledgeBase:
    from uuid import UUID
    result = await db.execute(
        select(KnowledgeBase).where(
            KnowledgeBase.id == UUID(kb_id),
            KnowledgeBase.organization_id == org_id,
            KnowledgeBase.is_active == True,
        )
    )
    kb = result.scalar_one_or_none()
    if not kb:
        raise HTTPException(status_code=404, detail="Knowledge base not found")
    return kb
