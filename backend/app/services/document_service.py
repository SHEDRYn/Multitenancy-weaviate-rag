from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document, ProcessingLog
from app.models.knowledge_base import KnowledgeBase


async def update_document_status(
    db: AsyncSession,
    doc_id: UUID,
    status: str,
    chunk_count: int | None = None,
    error_message: str | None = None,
) -> None:
    values = {"status": status}
    if chunk_count is not None:
        values["chunk_count"] = chunk_count
    if error_message is not None:
        values["error_message"] = error_message

    await db.execute(update(Document).where(Document.id == doc_id).values(**values))
    await db.commit()


async def add_processing_log(
    db: AsyncSession,
    doc_id: UUID,
    stage: str,
    message: str | None = None,
) -> None:
    log = ProcessingLog(
        document_id=doc_id,
        stage=stage,
        message=message,
    )
    db.add(log)
    await db.commit()


async def increment_kb_counters(
    db: AsyncSession,
    kb_id: UUID,
    chunk_count: int,
) -> None:
    """Обновляет денормализованные счётчики базы знаний."""
    from sqlalchemy import text
    await db.execute(
        text(
            "UPDATE knowledge_bases SET doc_count = doc_count + 1, "
            "total_chunks = total_chunks + :chunks WHERE id = :kb_id"
        ),
        {"chunks": chunk_count, "kb_id": str(kb_id)},
    )
    await db.commit()
