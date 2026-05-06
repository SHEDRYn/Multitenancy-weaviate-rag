import os
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.deps import get_db, get_current_user
from app.models.document import Document, ProcessingLog
from app.models.knowledge_base import KnowledgeBase
from app.schemas.document import DocumentResponse, DocumentStatusResponse

router = APIRouter()

ALLOWED_MIME_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/msword",
    "text/plain",
}

UPLOAD_DIR = "/app/uploads"


@router.post("/upload", response_model=list[dict], status_code=status.HTTP_202_ACCEPTED)
async def upload_documents(
    kb_id: str = Form(...),
    files: list[UploadFile] = File(...),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Проверить что база знаний принадлежит организации
    from uuid import UUID as _UUID
    kb_result = await db.execute(
        select(KnowledgeBase).where(
            KnowledgeBase.id == _UUID(kb_id),
            KnowledgeBase.organization_id == current_user.organization_id,
            KnowledgeBase.is_active == True,
        )
    )
    kb = kb_result.scalar_one_or_none()
    if not kb:
        raise HTTPException(status_code=404, detail="Knowledge base not found")

    results = []
    for file in files:
        if file.content_type not in ALLOWED_MIME_TYPES:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported file type: {file.content_type}. Allowed: PDF, DOCX, TXT",
            )

        # Проверка размера файла
        content = await file.read()
        if len(content) > settings.MAX_FILE_SIZE_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"File too large. Max size: {settings.MAX_FILE_SIZE_MB}MB",
            )

        # Сохранить файл на диск
        safe_filename = f"{uuid.uuid4()}_{file.filename}"
        file_path = os.path.join(UPLOAD_DIR, safe_filename)
        os.makedirs(UPLOAD_DIR, exist_ok=True)
        with open(file_path, "wb") as f:
            f.write(content)

        # Создать запись в PostgreSQL
        doc = Document(
            knowledge_base_id=_UUID(kb_id),
            organization_id=current_user.organization_id,
            filename=safe_filename,
            original_filename=file.filename,
            file_size=len(content),
            mime_type=file.content_type,
            status="pending",
            uploaded_by=current_user.id,
        )
        db.add(doc)
        await db.flush()

        # Запустить Celery задачу
        from app.worker.tasks import process_document
        task = process_document.delay(
            doc_id=str(doc.id),
            file_path=file_path,
            kb_id=kb_id,
            org_id=str(current_user.organization_id),
        )
        doc.celery_task_id = task.id
        results.append({"doc_id": str(doc.id), "task_id": task.id, "filename": file.filename})

    await db.commit()
    return results


@router.get("/", response_model=list[DocumentResponse])
async def list_documents(
    kb_id: str | None = None,
    limit: int = 50,
    offset: int = 0,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from uuid import UUID as _UUID
    query = select(Document).where(
        Document.organization_id == current_user.organization_id
    )
    if kb_id:
        query = query.where(Document.knowledge_base_id == _UUID(kb_id))
    query = query.order_by(Document.created_at.desc()).limit(limit).offset(offset)
    result = await db.execute(query)
    docs = result.scalars().all()
    return [DocumentResponse.model_validate(d) for d in docs]


@router.get("/{doc_id}", response_model=DocumentResponse)
async def get_document(
    doc_id: str,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    doc = await _get_doc_or_404(doc_id, current_user.organization_id, db)
    return DocumentResponse.model_validate(doc)


@router.get("/{doc_id}/status", response_model=DocumentStatusResponse)
async def get_document_status(
    doc_id: str,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    doc = await _get_doc_or_404(doc_id, current_user.organization_id, db)
    logs_result = await db.execute(
        select(ProcessingLog)
        .where(ProcessingLog.document_id == doc.id)
        .order_by(ProcessingLog.created_at.asc())
    )
    logs = [{"stage": l.stage, "message": l.message, "created_at": str(l.created_at)}
            for l in logs_result.scalars().all()]

    return DocumentStatusResponse(
        id=str(doc.id),
        status=doc.status,
        chunk_count=doc.chunk_count,
        error_message=doc.error_message,
        logs=logs,
    )


@router.delete("/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    doc_id: str,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    doc = await _get_doc_or_404(doc_id, current_user.organization_id, db)

    # Удалить чанки из Weaviate
    try:
        from app.services.weaviate_client import get_weaviate_client
        from app.services.weaviate_init import COLLECTION_NAME
        from weaviate.classes.query import Filter
        client = get_weaviate_client()
        collection = client.collections.get(COLLECTION_NAME)
        tenant_coll = collection.with_tenant(f"org_{current_user.organization_id}")
        tenant_coll.data.delete_many(
            where=Filter.by_property("doc_id").equal(doc_id)
        )
    except Exception as e:
        import structlog
        structlog.get_logger().warning("Failed to delete chunks from Weaviate", error=str(e))

    # Обновить счётчики базы знаний
    if doc.chunk_count:
        from sqlalchemy import text
        await db.execute(
            text(
                "UPDATE knowledge_bases SET doc_count = GREATEST(doc_count - 1, 0), "
                "total_chunks = GREATEST(total_chunks - :chunks, 0) WHERE id = :kb_id"
            ),
            {"chunks": doc.chunk_count, "kb_id": str(doc.knowledge_base_id)},
        )

    await db.delete(doc)
    await db.commit()


async def _get_doc_or_404(doc_id: str, org_id, db: AsyncSession) -> Document:
    from uuid import UUID as _UUID
    result = await db.execute(
        select(Document).where(
            Document.id == _UUID(doc_id),
            Document.organization_id == org_id,
        )
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc
