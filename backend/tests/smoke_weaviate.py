"""
Smoke тест Weaviate: проверяет ключевые сценарии multi-tenancy.
Запуск: python tests/smoke_weaviate.py
Требует: запущенный docker-compose (weaviate на :8080)
"""
import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))


def main():
    from app.core.config import settings
    from app.services.weaviate_client import get_weaviate_client
    from app.services.weaviate_init import init_knowledge_base_collection, COLLECTION_NAME
    from app.services.tenant_service import create_tenant, delete_tenant, get_tenant_status

    print(f"Connecting to Weaviate at {settings.WEAVIATE_URL}...")
    client = get_weaviate_client()
    print(f"✓ Connected. Weaviate ready: {client.is_ready()}")

    # ── 1. Инициализация коллекции ─────────────────────────────────────────
    print("\n[1] Initializing KnowledgeBase collection...")
    init_knowledge_base_collection(client)
    assert client.collections.exists(COLLECTION_NAME), "Collection not created!"
    print(f"✓ Collection '{COLLECTION_NAME}' exists")

    # ── 2. Создание тенанта ────────────────────────────────────────────────
    test_org_id = str(uuid.uuid4())
    print(f"\n[2] Creating tenant for org: {test_org_id}")
    create_tenant(test_org_id, client)
    status = get_tenant_status(test_org_id, client)
    print(f"✓ Tenant created, status: {status}")
    assert status in ("ACTIVE", "HOT"), f"Unexpected status: {status}"

    # ── 3. Вставка объектов (batch) ────────────────────────────────────────
    print("\n[3] Inserting test objects...")
    collection = client.collections.get(COLLECTION_NAME)
    tenant_coll = collection.with_tenant(f"org_{test_org_id}")

    import weaviate.classes as wvc

    test_kb_id = str(uuid.uuid4())
    test_doc_id = str(uuid.uuid4())

    objects = [
        wvc.data.DataObject(
            properties={
                "content": "RAG — это Retrieval-Augmented Generation, метод улучшения LLM с помощью внешних источников.",
                "doc_id": test_doc_id,
                "source": "test_document.pdf",
                "page": 1,
                "chunk_index": 0,
                "collection_id": test_kb_id,
            },
            vector=[0.1] * 1024,   # тестовый вектор
        ),
        wvc.data.DataObject(
            properties={
                "content": "Weaviate поддерживает multi-tenancy: каждый тенант имеет изолированный шард данных.",
                "doc_id": test_doc_id,
                "source": "test_document.pdf",
                "page": 2,
                "chunk_index": 1,
                "collection_id": test_kb_id,
            },
            vector=[0.2] * 1024,
        ),
        wvc.data.DataObject(
            properties={
                "content": "Hybrid search комбинирует BM25 (ключевые слова) и векторный поиск для лучшего recall.",
                "doc_id": test_doc_id,
                "source": "test_document.pdf",
                "page": 3,
                "chunk_index": 2,
                "collection_id": test_kb_id,
            },
            vector=[0.3] * 1024,
        ),
    ]

    result = tenant_coll.data.insert_many(objects)
    assert not result.has_errors, f"Insert errors: {result.errors}"
    print(f"✓ Inserted {len(objects)} objects")

    # ── 4. Hybrid search ────────────────────────────────────────────────────
    print("\n[4] Testing hybrid search...")
    from weaviate.classes.query import Filter, MetadataQuery

    search_results = tenant_coll.query.hybrid(
        query="что такое RAG система",
        vector=[0.1] * 1024,
        alpha=0.5,
        limit=3,
        filters=Filter.by_property("collection_id").equal(test_kb_id),
        return_metadata=MetadataQuery(score=True),
    )
    assert len(search_results.objects) > 0, "Hybrid search returned no results!"
    print(f"✓ Hybrid search returned {len(search_results.objects)} results")
    for obj in search_results.objects:
        score = obj.metadata.score if obj.metadata else "N/A"
        print(f"  - score={score:.4f}: {obj.properties['content'][:60]}...")

    # ── 5. Фильтрация по doc_id ────────────────────────────────────────────
    print("\n[5] Testing filter by doc_id...")
    filtered = tenant_coll.query.fetch_objects(
        filters=Filter.by_property("doc_id").equal(test_doc_id),
        limit=10,
    )
    assert len(filtered.objects) == 3, f"Expected 3 objects, got {len(filtered.objects)}"
    print(f"✓ Filter by doc_id returned {len(filtered.objects)} objects")

    # ── 6. Удаление тенанта ────────────────────────────────────────────────
    print(f"\n[6] Deleting tenant org_{test_org_id}...")
    delete_tenant(test_org_id, client)
    status_after = get_tenant_status(test_org_id, client)
    assert status_after is None, f"Tenant still exists after deletion: {status_after}"
    print("✓ Tenant deleted successfully")

    print("\n" + "="*50)
    print("✅ All Weaviate smoke tests PASSED")
    print("="*50)

    client.close()


if __name__ == "__main__":
    main()
