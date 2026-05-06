import weaviate
from weaviate.classes.config import Configure, Property, DataType, VectorDistances

from app.core.logging import get_logger

logger = get_logger(__name__)

COLLECTION_NAME = "KnowledgeBase"


def init_knowledge_base_collection(client: weaviate.WeaviateClient) -> None:
    """
    Создаёт коллекцию KnowledgeBase при первом запуске системы.

    Архитектурные решения:
    - multi_tenancy: каждая организация = отдельный шард (изоляция данных)
    - auto_tenant_creation: тенант создаётся при первой вставке (удобно для тестов)
    - auto_tenant_activation: Inactive тенант автоматически активируется при запросе
    - dynamic index: Flat (<10k объектов) → HNSW (≥10k), экономит RAM для малых тенантов
    - RQ 8-bit: 4x сжатие при 98-99% recall, не требует фазы обучения (лучше PQ)
    """
    if client.collections.exists(COLLECTION_NAME):
        logger.info("KnowledgeBase collection already exists, skipping init")
        return

    client.collections.create(
        name=COLLECTION_NAME,

        # Multi-tenancy: один шард на организацию
        multi_tenancy_config=Configure.multi_tenancy(
            enabled=True,
            auto_tenant_creation=True,
            auto_tenant_activation=True,
        ),

        # Dynamic index: автоматически Flat → HNSW при > 10k объектов
        # Flat: без квантайзера (RQ/SQ не поддерживаются для flat в Weaviate)
        # HNSW: RQ 8-bit — 4x сжатие при 98-99% recall, без фазы обучения
        vector_index_config=Configure.VectorIndex.dynamic(
            threshold=10000,
            hnsw=Configure.VectorIndex.hnsw(
                distance_metric=VectorDistances.COSINE,
                ef_construction=128,
                max_connections=32,
                quantizer=Configure.VectorIndex.Quantizer.rq(
                    bits=8,
                    rescore_limit=20,
                ),
            ),
            flat=Configure.VectorIndex.flat(
                distance_metric=VectorDistances.COSINE,
            ),
        ),

        # Свойства чанка документа
        properties=[
            Property(
                name="content",
                data_type=DataType.TEXT,
                description="Текст чанка документа",
                index_filterable=True,
                index_searchable=True,   # BM25 поиск
            ),
            Property(
                name="doc_id",
                data_type=DataType.TEXT,
                description="UUID документа из PostgreSQL",
                index_filterable=True,
                index_searchable=False,
            ),
            Property(
                name="source",
                data_type=DataType.TEXT,
                description="Имя исходного файла",
                index_filterable=True,
                index_searchable=False,
            ),
            Property(
                name="page",
                data_type=DataType.INT,
                description="Номер страницы в исходном документе",
                index_filterable=True,
            ),
            Property(
                name="chunk_index",
                data_type=DataType.INT,
                description="Порядковый номер чанка в документе",
                index_filterable=True,
            ),
            Property(
                name="collection_id",
                data_type=DataType.TEXT,
                description="UUID базы знаний из PostgreSQL",
                index_filterable=True,
            ),
        ],
    )

    logger.info("KnowledgeBase collection created", collection=COLLECTION_NAME)
