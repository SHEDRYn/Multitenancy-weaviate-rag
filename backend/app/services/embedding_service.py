from sentence_transformers import SentenceTransformer

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_instance: "EmbeddingService | None" = None


class EmbeddingService:
    """
    Singleton сервис для генерации эмбеддингов.

    Модель: multilingual-e5-large
    - Поддерживает русский язык нативно
    - 1024 измерения, 512 токенов контекста
    - Доступна через HuggingFace без API-ключей
    - Требует префикс: "query: " для запросов, "passage: " для документов
    """

    def __init__(self):
        logger.info("Loading embedding model", model=settings.EMBEDDING_MODEL)
        self.model = SentenceTransformer(settings.EMBEDDING_MODEL)
        logger.info("Embedding model loaded")

    def encode_documents(self, texts: list[str]) -> list[list[float]]:
        """Эмбеддинги для документных чанков (с префиксом 'passage: ')."""
        prefixed = [f"passage: {t}" for t in texts]
        return self.model.encode(prefixed, normalize_embeddings=True).tolist()

    def encode_query(self, query: str) -> list[float]:
        """Эмбеддинг для поискового запроса (с префиксом 'query: ')."""
        return self.model.encode([f"query: {query}"], normalize_embeddings=True)[0].tolist()


def get_embedding_service() -> EmbeddingService:
    global _instance
    if _instance is None:
        _instance = EmbeddingService()
    return _instance
