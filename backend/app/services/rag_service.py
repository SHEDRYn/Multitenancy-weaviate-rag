import time
from typing import AsyncGenerator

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
    1. Embed вопрос (multilingual-e5-large)
    2. Hybrid search в Weaviate (BM25 + vector, alpha=0.5)
    3. Reranking (cross-encoder/ms-marco-MiniLM-L-6-v2)
    4. Сборка контекста с источниками
    5. LLM streaming (через LiteLLM)
    6. Сохранение в query_history
    """
    start_time = time.time()

    # ── 1. Embed вопрос ──────────────────────────────────────────────────────
    from app.services.embedding_service import get_embedding_service
    emb_svc = get_embedding_service()
    query_vector = emb_svc.encode_query(question)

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
        alpha=0.5,          # 0 = только BM25, 1 = только vector
        limit=20,           # overfetch для reranking
        filters=Filter.by_property("collection_id").equal(kb_id),
        return_metadata=MetadataQuery(score=True),
    )

    if not results.objects:
        yield {"type": "chunk", "content": "По вашему запросу информация не найдена в базе знаний."}
        return

    # ── 3. Reranking (cross-encoder) ─────────────────────────────────────────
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

    reranked = _rerank(question, candidates, top_k=5)

    # ── 4. Контекст с источниками ─────────────────────────────────────────────
    context_parts = [
        f"[Источник: {c['source']}, стр. {c['page']}]\n{c['content']}"
        for c in reranked
    ]
    context = "\n\n---\n\n".join(context_parts)

    sources = [
        {
            "doc_id": c["doc_id"],
            "filename": c["source"],
            "page": c["page"],
            "score": c["score"],
        }
        for c in reranked
    ]

    # ── 5. LLM streaming ─────────────────────────────────────────────────────
    system_prompt = (
        "Ты — помощник, отвечающий на вопросы на основе предоставленного контекста. "
        "Отвечай только на основе контекста. Если ответа нет в контексте — скажи об этом. "
        "Цитируй источники в ответе."
    )
    user_prompt = f"Контекст:\n{context}\n\nВопрос: {question}"

    import litellm
    full_answer = []
    tokens_used = 0

    try:
        response = await litellm.acompletion(
            model=settings.LLM_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            stream=True,
            api_key=settings.OPENAI_API_KEY,
        )

        async for chunk in response:
            delta = chunk.choices[0].delta.content
            if delta:
                full_answer.append(delta)
                yield {"type": "chunk", "content": delta}

    except Exception as e:
        logger.error("LLM streaming failed", error=str(e))
        yield {"type": "chunk", "content": f"Ошибка генерации ответа: {str(e)}"}

    # Источники отправляем в конце стрима
    yield {"type": "sources", "sources": sources}

    # ── 6. Сохранение в query_history ────────────────────────────────────────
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


def _rerank(question: str, candidates: list[dict], top_k: int = 5) -> list[dict]:
    """
    Cross-encoder reranking для улучшения релевантности результатов.
    Модель: cross-encoder/ms-marco-MiniLM-L-6-v2
    """
    if len(candidates) <= top_k:
        return candidates

    try:
        from sentence_transformers import CrossEncoder
        reranker = _get_reranker()
        pairs = [(question, c["content"]) for c in candidates]
        scores = reranker.predict(pairs)
        for i, score in enumerate(scores):
            candidates[i]["rerank_score"] = float(score)
        candidates.sort(key=lambda x: x.get("rerank_score", 0), reverse=True)
    except Exception as e:
        logger.warning("Reranking failed, using original order", error=str(e))

    return candidates[:top_k]


_reranker_instance = None


def _get_reranker():
    global _reranker_instance
    if _reranker_instance is None:
        from sentence_transformers import CrossEncoder
        _reranker_instance = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")
    return _reranker_instance
