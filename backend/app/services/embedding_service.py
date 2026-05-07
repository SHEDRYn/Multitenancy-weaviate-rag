from openai import AsyncOpenAI

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_instance: "EmbeddingService | None" = None


class EmbeddingService:
    def __init__(self):
        self._client = AsyncOpenAI(
            api_key=settings.EMBEDDING_API_KEY,
            base_url=settings.EMBEDDING_API_BASE or None,
        )
        logger.info("Embedding service initialized", model=settings.EMBEDDING_MODEL)

    async def _embed(self, texts: list[str]) -> list[list[float]]:
        result = []
        for i in range(0, len(texts), settings.EMBEDDING_BATCH_SIZE):
            batch = texts[i : i + settings.EMBEDDING_BATCH_SIZE]
            response = await self._client.embeddings.create(
                model=settings.EMBEDDING_MODEL,
                input=batch,
            )
            result.extend(item.embedding for item in response.data)
        return result

    async def encode_documents(self, texts: list[str]) -> list[list[float]]:
        return await self._embed([f"passage: {t}" for t in texts])

    async def encode_query(self, query: str) -> list[float]:
        return (await self._embed([f"query: {query}"]))[0]


def get_embedding_service() -> EmbeddingService:
    global _instance
    if _instance is None:
        _instance = EmbeddingService()
    return _instance
