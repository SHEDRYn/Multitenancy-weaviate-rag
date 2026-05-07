import time
from typing import AsyncGenerator

from openai import AsyncOpenAI

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


async def query_rag(
    org_id: str,
    kb_id: str,
    question: str,
    user_id: str,
    db,
) -> AsyncGenerator[dict, None]:
    """
    RAG Pipeline:
    1. Embed вопрос
    2. Hybrid search в Weaviate (BM25 + vector, alpha=0.5)
    3. Сборка контекста с источниками
    4. LLM streaming
    5. Сохранение в query_history
    """
    start_time = time.time()

    # ── 1. Embed вопрос ──────────────────────────────────────────────────────
    from app.services.embedding_service import get_embedding_service
    emb_svc = get_embedding_service()
    query_vector = await emb_svc.encode_query(question)

    # ── 2. Hybrid search ─────────────────────────────────────────────────────
    from app.services.weaviate_client import get_weaviate_client
    from app.services.weaviate_init import COLLECTION_NAME
    from weaviate.classes.query import Filter, MetadataQuery

    client = get_weaviate_client()
    collection = client.collections.get(COLLECTION_NAME)
    tenant_coll = collection.with_tenant(f"org_{org_id}")

    results = tenant_coll.query.hybrid(
        query=question,
        vector=query_vector,
        alpha=0.5,
        limit=5,
        filters=Filter.by_property("collection_id").equal(kb_id),
        return_metadata=MetadataQuery(score=True),
    )

    if not results.objects:
        yield {"type": "chunk", "content": "По вашему запросу информация не найдена в базе знаний."}
        return

    # ── 3. Контекст с источниками ─────────────────────────────────────────────
    candidates = [
        {
            "content": obj.properties["content"],
            "doc_id": obj.properties["doc_id"],
            "source": obj.properties["source"],
            "page": obj.properties.get("page", 1),
            "score": obj.metadata.score if obj.metadata else 0.0,
        }
        for obj in results.objects
    ]

    # Дедупликация: для одного (doc_id, page) оставляем чанк с наивысшим score
    seen: dict = {}
    for c in candidates:
        key = (c["doc_id"], c["page"])
        if key not in seen or c["score"] > seen[key]["score"]:
            seen[key] = c
    candidates = sorted(seen.values(), key=lambda x: x["score"], reverse=True)

    # Фильтрация: убираем источники ниже 20% от лучшего score
    if candidates:
        threshold = candidates[0]["score"] * 0.2
        candidates = [c for c in candidates if c["score"] >= threshold]

    context_parts = [
        f"[Источник: {c['source']}, стр. {c['page']}]\n{c['content']}"
        for c in candidates
    ]
    context = "\n\n---\n\n".join(context_parts)

    sources = [
        {
            "doc_id": c["doc_id"],
            "filename": c["source"],
            "page": c["page"],
            "score": c["score"],
        }
        for c in candidates
    ]

    # ── 4. LLM streaming ─────────────────────────────────────────────────────
    system_prompt = (
        "Ты — помощник, отвечающий на вопросы на основе предоставленного контекста. "
        "Отвечай только на основе контекста. Если ответа нет в контексте — скажи об этом. "
        "Цитируй источники в ответе."
    )
    user_prompt = f"Контекст:\n{context}\n\nВопрос: {question}"

    llm = AsyncOpenAI(
        api_key=settings.LLM_API_KEY,
        base_url=settings.LLM_API_BASE or None,
    )
    full_answer = []

    try:
        response = await llm.chat.completions.create(
            model=settings.LLM_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            stream=True,
        )

        async for chunk in response:
            delta = chunk.choices[0].delta.content
            if delta:
                full_answer.append(delta)
                yield {"type": "chunk", "content": delta}

    except Exception as e:
        logger.error("LLM streaming failed", error=str(e))
        yield {"type": "chunk", "content": f"Ошибка генерации ответа: {str(e)}"}

    yield {"type": "sources", "sources": sources}

    # ── 5. Сохранение в query_history ────────────────────────────────────────
    latency_ms = int((time.time() - start_time) * 1000)
    answer_text = "".join(full_answer)

    try:
        from app.models.query_history import QueryHistory
        from uuid import UUID
        qh = QueryHistory(
            organization_id=UUID(org_id),
            knowledge_base_id=UUID(kb_id),
            user_id=UUID(user_id),
            query=question,
            answer=answer_text,
            sources=sources,
            llm_model=settings.LLM_MODEL,
            latency_ms=latency_ms,
        )
        db.add(qh)
        await db.commit()
    except Exception as e:
        logger.warning("Failed to save query history", error=str(e))
