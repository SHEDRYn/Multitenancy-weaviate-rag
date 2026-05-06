from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator

from app.core.config import settings
from app.core.logging import setup_logging, get_logger

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup/shutdown: инициализация Weaviate коллекции и проверка подключений."""
    setup_logging()
    logger.info("Starting RAG Knowledge Base", environment=settings.ENVIRONMENT)

    # Инициализация Weaviate коллекции KnowledgeBase (если не существует)
    try:
        from app.services.weaviate_client import get_weaviate_client
        from app.services.weaviate_init import init_knowledge_base_collection
        client = get_weaviate_client()
        init_knowledge_base_collection(client)
        logger.info("Weaviate collection initialized")
    except Exception as e:
        logger.error("Weaviate initialization failed", error=str(e))
        # Не падаем при старте — Weaviate может быть временно недоступен

    yield

    logger.info("Shutting down RAG Knowledge Base")
    try:
        from app.services.weaviate_client import close_weaviate_client
        close_weaviate_client()
    except Exception:
        pass


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        version="1.0.0",
        description="SaaS RAG Knowledge Base с поддержкой multi-tenancy через Weaviate",
        lifespan=lifespan,
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
    )

    # CORS — в production ограничить конкретными доменами
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"] if settings.DEBUG else ["https://yourdomain.com"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Prometheus метрики
    Instrumentator().instrument(app).expose(app, endpoint="/metrics")

    # API роуты
    from app.api.v1.auth import router as auth_router
    from app.api.v1.collections import router as collections_router
    from app.api.v1.documents import router as documents_router
    from app.api.v1.query import router as query_router
    from app.api.v1.admin import router as admin_router

    app.include_router(auth_router, prefix="/api/v1/auth", tags=["auth"])
    app.include_router(collections_router, prefix="/api/v1/collections", tags=["collections"])
    app.include_router(documents_router, prefix="/api/v1/documents", tags=["documents"])
    app.include_router(query_router, prefix="/api/v1/query", tags=["query"])
    app.include_router(admin_router, prefix="/api/v1/admin", tags=["admin"])

    @app.get("/health", tags=["health"])
    async def health_check():
        return {"status": "ok", "app": settings.APP_NAME}

    return app


app = create_app()
