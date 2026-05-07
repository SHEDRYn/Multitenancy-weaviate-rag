# ПРИЛОЖЕНИЕ А
## OpenAPI-спецификация REST API системы

### А.1. Назначение

Настоящее приложение содержит расширенное описание REST API разработанной RAG Knowledge Base. Полная интерактивная OpenAPI-спецификация доступна в Swagger UI по адресу `http://<host>/api/docs` при запущенной системе.

### А.2. Расширенная таблица эндпоинтов

| Метод | Путь | Тело запроса | Тело ответа | Статусы |
|---|---|---|---|---|
| POST | /api/v1/auth/register | `{org_name, email, password}` | `{access_token, token_type, user}` | 200, 400, 422 |
| POST | /api/v1/auth/login | `{email, password}` | `{access_token, token_type}` + cookie refresh | 200, 401, 422 |
| POST | /api/v1/auth/refresh | — (cookie) | `{access_token, token_type}` | 200, 401 |
| POST | /api/v1/auth/logout | — (cookie) | `{message}` | 200, 401 |
| GET | /api/v1/auth/me | — | `{id, email, role, organization_id}` | 200, 401 |
| GET | /api/v1/collections/ | — | `[{id, name, description, doc_count, total_chunks}]` | 200, 401 |
| POST | /api/v1/collections/ | `{name, description?}` | `{id, name, description, is_active}` | 201, 401, 422 |
| GET | /api/v1/collections/{id} | — | `{id, name, description, doc_count, total_chunks}` | 200, 401, 404 |
| PUT | /api/v1/collections/{id} | `{name?, description?}` | `{id, name, description}` | 200, 401, 404, 422 |
| DELETE | /api/v1/collections/{id} | — | `{message}` | 200, 401, 404 |
| POST | /api/v1/documents/upload | multipart/form-data: `file`, `knowledge_base_id` | `{doc_id, task_id, status}` | 202, 401, 413, 422 |
| GET | /api/v1/documents/ | query: `knowledge_base_id` | `[{id, filename, status, chunk_count}]` | 200, 401 |
| GET | /api/v1/documents/{id}/status | — | `{id, status, chunk_count, logs: [...]}` | 200, 401, 404 |
| DELETE | /api/v1/documents/{id} | — | `{message}` | 200, 401, 404 |
| POST | /api/v1/query/ | `{knowledge_base_id, question}` | SSE: `{type, content}` / `{type, sources}` | 200, 401, 422, 429 |
| GET | /api/v1/query/history | query: `knowledge_base_id?`, `limit?` | `[{id, query, answer, sources, latency_ms}]` | 200, 401 |
| GET | /api/v1/admin/tenants | — | `[{org_id, name, tenant_state}]` | 200, 401, 403 |
| POST | /api/v1/admin/tenants/{id}/activate | — | `{message}` | 200, 401, 403, 404 |
| POST | /api/v1/admin/tenants/{id}/deactivate | — | `{message}` | 200, 401, 403, 404 |
| GET | /health | — | `{status: "ok"}` | 200 |
| GET | /metrics | — | Prometheus text format | 200 |

### А.3. Примеры запросов (cURL)

**Регистрация организации:**
```bash
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"org_name": "ООО Рога и Копыта", "email": "admin@example.com", "password": "secret123"}'
```

**Вход и получение токена:**
```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -c cookies.txt \
  -d '{"email": "admin@example.com", "password": "secret123"}'
# Ответ: {"access_token": "eyJ...", "token_type": "bearer"}
```

**Загрузка документа:**
```bash
curl -X POST http://localhost:8000/api/v1/documents/upload \
  -H "Authorization: Bearer eyJ..." \
  -F "file=@contract.pdf" \
  -F "knowledge_base_id=<kb_uuid>"
# Ответ: {"doc_id": "<uuid>", "task_id": "<celery_task_id>", "status": "pending"}
```

**RAG-запрос (SSE):**
```bash
curl -X POST http://localhost:8000/api/v1/query/ \
  -H "Authorization: Bearer eyJ..." \
  -H "Accept: text/event-stream" \
  -H "Content-Type: application/json" \
  -d '{"knowledge_base_id": "<kb_uuid>", "question": "Что говорится в договоре о сроках?"}'
# Поток ответов:
# data: {"type": "chunk", "content": "Согласно"}
# data: {"type": "chunk", "content": " договору"}
# ...
# data: {"type": "sources", "sources": [{"filename": "contract.pdf", "page": 3, "score": 0.92}]}
```

### А.4. Схемы данных

**QueryRequest:**
```json
{
  "knowledge_base_id": "string (UUID)",
  "question": "string (min: 3, max: 2000 символов)"
}
```

**Document (статус):**
```json
{
  "id": "string (UUID)",
  "filename": "string",
  "original_filename": "string",
  "status": "pending | processing | completed | failed",
  "chunk_count": "integer | null",
  "error_message": "string | null",
  "logs": [
    {"stage": "parsing", "status": "completed", "message": "...", "created_at": "..."}
  ]
}
```

**SSE-событие (chunk):**
```json
{"type": "chunk", "content": "фрагмент текста"}
```

**SSE-событие (sources):**
```json
{
  "type": "sources",
  "sources": [
    {
      "doc_id": "string (UUID)",
      "filename": "contract.pdf",
      "page": 3,
      "score": 0.921
    }
  ]
}
```
