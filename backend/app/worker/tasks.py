import asyncio
import os
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.worker.celery_app import celery_app
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


def _run_async(coro):
    """Запускает корутину в синхронном контексте Celery."""
    return asyncio.run(coro)


@asynccontextmanager
async def _celery_db():
    """Engine с NullPool для Celery: каждая задача создаёт своё соединение,
    не конфликтуя с event loop'ами других задач."""
    engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    try:
        session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
        async with session_factory() as session:
            yield session
    finally:
        await engine.dispose()


@celery_app.task(
    name="app.worker.tasks.process_document",
    bind=True,
    max_retries=3,
    default_retry_delay=60,
)
def process_document(self, doc_id: str, file_path: str, kb_id: str, org_id: str):
    """
    Асинхронная обработка документа:
    1. Parse  — PDF/DOCX/TXT → текст постранично
    2. Chunk  — RecursiveCharacterTextSplitter (512 токенов, overlap 50)
    3. Embed  — multilingual-e5-large → векторы
    4. Index  — batch вставка в Weaviate (тенант org_{org_id})
    5. Update — documents.status = 'completed', chunk_count = N
    """
    return _run_async(_process_document_async(doc_id, file_path, kb_id, org_id))


async def _process_document_async(doc_id: str, file_path: str, kb_id: str, org_id: str):
    from app.models.document import Document
    from sqlalchemy import select

    async with _celery_db() as db:
        # Получить метаданные документа
        result = await db.execute(select(Document).where(Document.id == UUID(doc_id)))
        doc = result.scalar_one_or_none()
        if not doc:
            logger.error("Document not found", doc_id=doc_id)
            return

        mime_type = doc.mime_type
        filename = doc.original_filename

        from app.services.document_service import update_document_status, add_processing_log, increment_kb_counters

        try:
            # ── 1. Parse ────────────────────────────────────────────────────
            await update_document_status(db, UUID(doc_id), "processing")
            await add_processing_log(db, UUID(doc_id), "parsing", f"Parsing {filename}")

            from app.processors import get_processor
            processor = get_processor(mime_type)
            if not processor:
                raise ValueError(f"No processor for mime type: {mime_type}")

            pages = processor.parse(file_path, filename)
            await add_processing_log(db, UUID(doc_id), "chunking", f"Parsed {len(pages)} pages")

            # ── 2. Chunk ─────────────────────────────────────────────────────
            from app.processors.chunker import chunk_parsed_pages
            chunks = chunk_parsed_pages(pages)
            await add_processing_log(db, UUID(doc_id), "embedding", f"Created {len(chunks)} chunks")

            # ── 3. Embed ─────────────────────────────────────────────────────
            from app.services.embedding_service import get_embedding_service
            embedding_svc = get_embedding_service()
            texts = [c["text"] for c in chunks]
            vectors = await embedding_svc.encode_documents(texts)

            # ── 4. Index в Weaviate ──────────────────────────────────────────
            await add_processing_log(db, UUID(doc_id), "indexing", f"Indexing {len(chunks)} chunks into Weaviate")
            from app.services.weaviate_client import get_weaviate_client
            from app.services.weaviate_init import COLLECTION_NAME
            import weaviate.classes as wvc

            client = get_weaviate_client()
            collection = client.collections.get(COLLECTION_NAME)
            tenant_coll = collection.with_tenant(f"org_{org_id}")

            batch_size = 100
            for i in range(0, len(chunks), batch_size):
                batch_chunks = chunks[i:i + batch_size]
                batch_vectors = vectors[i:i + batch_size]

                objects = [
                    wvc.data.DataObject(
                        properties={
                            "content": chunk["text"],
                            "doc_id": doc_id,
                            "source": chunk["source"],
                            "page": chunk["page"],
                            "chunk_index": chunk["chunk_index"],
                            "collection_id": kb_id,
                        },
                        vector=vector,
                    )
                    for chunk, vector in zip(batch_chunks, batch_vectors)
                ]
                tenant_coll.data.insert_many(objects)

            # ── 5. Update статус ─────────────────────────────────────────────
            await update_document_status(db, UUID(doc_id), "completed", chunk_count=len(chunks))
            await increment_kb_counters(db, UUID(kb_id), len(chunks))
            await add_processing_log(db, UUID(doc_id), "completed", f"Successfully indexed {len(chunks)} chunks")
            logger.info("Document processed", doc_id=doc_id, chunks=len(chunks))

        except Exception as e:
            logger.error("Document processing failed", doc_id=doc_id, error=str(e))
            await update_document_status(db, UUID(doc_id), "failed", error_message=str(e))
            await add_processing_log(db, UUID(doc_id), "failed", str(e))
            raise

        finally:
            # Удалить временный файл после обработки
            try:
                if os.path.exists(file_path):
                    os.remove(file_path)
            except Exception:
                pass


@celery_app.task(name="app.worker.tasks.manage_tenant_states")
def manage_tenant_states():
    """
    Автоматическое управление состояниями тенантов Weaviate.
    Запускается Celery beat каждые 6 часов.

    - INACTIVE: нет запросов > 7 дней → данные на SSD (экономия RAM)
    - OFFLOADED: нет запросов > 30 дней, план enterprise → данные в S3
    """
    return _run_async(_manage_tenant_states_async())


async def _manage_tenant_states_async():
    from sqlalchemy import select, text
    from app.models.organization import Organization
    from app.services.tenant_service import deactivate_tenant, offload_tenant

    async with _celery_db() as db:
        now = datetime.now(timezone.utc)
        inactive_threshold = now - timedelta(days=7)
        offload_threshold = now - timedelta(days=30)

        # Организации без активности > 7 дней
        idle_orgs = await db.execute(
            text("""
                SELECT o.id, o.plan
                FROM organizations o
                LEFT JOIN (
                    SELECT organization_id, MAX(created_at) as last_query
                    FROM query_history
                    GROUP BY organization_id
                ) qh ON qh.organization_id = o.id
                WHERE o.is_active = true
                AND (qh.last_query IS NULL OR qh.last_query < :threshold)
            """),
            {"threshold": inactive_threshold},
        )

        for row in idle_orgs.fetchall():
            org_id, plan = str(row[0]), row[1]
            try:
                if plan == "enterprise":
                    last_query_row = await db.execute(
                        text("SELECT MAX(created_at) FROM query_history WHERE organization_id = :id"),
                        {"id": org_id},
                    )
                    last_query = last_query_row.scalar()
                    if last_query and (now - last_query) > (offload_threshold - now):
                        offload_tenant(org_id)
                        continue
                deactivate_tenant(org_id)
            except Exception as e:
                logger.warning("Failed to update tenant state", org_id=org_id, error=str(e))


@celery_app.task(name="app.worker.tasks.heartbeat")
def heartbeat():
    logger.info("Celery worker heartbeat")
    return "ok"
