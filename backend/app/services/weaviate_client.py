import weaviate
from weaviate.auth import Auth

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_client: weaviate.WeaviateClient | None = None


def get_weaviate_client() -> weaviate.WeaviateClient:
    """Singleton Weaviate v4 клиент с gRPC подключением."""
    global _client
    if _client is None or not _client.is_connected():
        logger.info(
            "Connecting to Weaviate",
            host=settings.WEAVIATE_HTTP_HOST,
            port=settings.WEAVIATE_HTTP_PORT,
            grpc_host=settings.WEAVIATE_GRPC_HOST,
        )
        _client = weaviate.connect_to_custom(
            http_host=settings.WEAVIATE_HTTP_HOST,
            http_port=settings.WEAVIATE_HTTP_PORT,
            http_secure=settings.WEAVIATE_SECURE,
            grpc_host=settings.WEAVIATE_GRPC_HOST,
            grpc_port=settings.WEAVIATE_GRPC_PORT,
            grpc_secure=settings.WEAVIATE_SECURE,
            auth_credentials=Auth.api_key(settings.WEAVIATE_API_KEY),
        )
    return _client


def close_weaviate_client() -> None:
    global _client
    if _client is not None:
        _client.close()
        _client = None
        logger.info("Weaviate client closed")
