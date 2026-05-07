# PLAN.md — Общий план разработки RAG SaaS

> Связанные файлы: `WEAVIATE.md`, `BACKEND.md`, `FRONTEND.md`, `POSTGRES.md`

---

## Что строим

**RAG Knowledge Base** — SaaS-платформа, позволяющая организациям загружать документы и задавать вопросы по ним через LLM с поиском по векторной базе знаний.

Ключевые сценарии:
- Организация регистрируется → получает изолированную базу знаний (тенант)
- Загружает PDF/DOCX/TXT документы → они обрабатываются асинхронно
- Задаёт вопросы в чат-интерфейсе → получает ответ с источниками в реальном времени (streaming)
- Неактивные тенанты автоматически переходят в Inactive/Offloaded для экономии ресурсов

---

## Архитектура системы

```
                        ┌─────────────────────────────────────────┐
                        │             DOCKER COMPOSE               │
                        │                                          │
  Пользователь          │  ┌──────────┐    ┌──────────────────┐   │
  (браузер)  ──────────►│  │  Nginx   │───►│  Frontend        │   │
                        │  │ :80/:443 │    │  React/TS :3000  │   │
                        │  └────┬─────┘    └──────────────────┘   │
                        │       │                                  │
                        │       ▼                                  │
                        │  ┌──────────────────┐                   │
                        │  │  Backend         │                   │
                        │  │  FastAPI :8000   │                   │
                        │  └──┬───────┬───────┘                   │
                        │     │       │                            │
                        │     ▼       ▼                            │
                        │  ┌──────┐ ┌──────────┐                  │
                        │  │ PG   │ │ Weaviate │                  │
                        │  │:5432 │ │ :8080    │                  │
                        │  └──────┘ └──────────┘                  │
                        │                                          │
                        │  ┌──────┐ ┌──────────────┐             │
                        │  │Redis │ │Celery Worker │             │
                        │  │:6379 │ │(сайдкар)     │             │
                        │  └──────┘ └──────────────┘             │
                        └─────────────────────────────────────────┘
```

**Контейнеры:**
| Контейнер | Технология | Назначение | Файл |
|-----------|-----------|-----------|------|
| `weaviate` | Weaviate 1.33+ | Векторное хранилище, multi-tenancy | `WEAVIATE.md` |
| `postgres` | PostgreSQL 16 | Метаданные: пользователи, документы | `POSTGRES.md` |
| `redis` | Redis 7 | Брокер Celery, кэш | `BACKEND.md` |
| `backend` | FastAPI (Python 3.12) | REST API, RAG логика | `BACKEND.md` |
| `celery` | Celery (сайдкар backend) | Асинхронная обработка документов | `BACKEND.md` |
| `frontend` | React 19 + Vite | Веб-интерфейс | `FRONTEND.md` |
| `nginx` | Nginx alpine | Reverse proxy | `BACKEND.md` |

---

## Ключевые технические решения

| Решение | Альтернатива | Обоснование выбора |
|---------|-------------|-------------------|
| Weaviate multi-tenancy | Отдельная коллекция/тенант | 1 шард/тенант: изоляция + масштаб до млн тенантов |
| Dynamic Index | Только HNSW | Авто Flat→HNSW при > 10к объектов; экономия RAM |
| RQ 8-bit quantization | PQ / SQ | 4x сжатие, 98-99% recall, без фазы обучения |
| Tenant States | Всегда Active | Inactive/Offloaded экономят до 80% RAM |
| Hybrid search | Только vector | BM25 + vector = лучший recall |
| Celery + Redis | Sync обработка | Документы > 10 МБ; не блокировать HTTP запрос |
| openai.AsyncOpenAI | LiteLLM / прямой httpx | Нативная поддержка base_url, async streaming, /embeddings |
| PostgreSQL | MongoDB | Реляционные связи (user→org→doc); ACID |

---

## Этапы разработки

### Этап 1: Инфраструктура и Weaviate
**Цель:** Запущенная база, проверенная схема, рабочий docker-compose.

- [x] Инициализация структуры папок проекта
- [x] `docker-compose.yml` со всеми сервисами
- [x] Конфигурация Weaviate (переменные окружения, модули)
- [x] Python-скрипт инициализации коллекции `KnowledgeBase` (multi-tenancy + dynamic index + RQ)
- [x] Базовые Weaviate smoke-тесты (создать тенант, добавить объект, найти)
- [x] `WEAVIATE.md` финализирован

**Статус:** ✅ Завершён (2026-05-06)

---

### Этап 2: Backend Core
**Цель:** Рабочий API с auth, загрузкой документов и хранением метаданных в PostgreSQL.

- [x] Структура папок `backend/`
- [x] `pyproject.toml` с зависимостями
- [x] Pydantic Settings (`core/config.py`)
- [x] SQLAlchemy 2.0 модели + Alembic миграции (см. `POSTGRES.md`)
- [x] JWT auth: register, login, refresh token
- [x] Tenant Service: создание тенанта в Weaviate при регистрации организации
- [x] Document processor: PDF (PyMuPDF), DOCX, TXT
- [x] Smart chunker (RecursiveCharacterTextSplitter)
- [x] Celery worker + задача `process_document`
- [x] API: upload, list docs, delete doc, статус обработки
- [x] `Dockerfile` backend

**Статус:** ✅ Завершён (2026-05-06)

---

### Этап 3: RAG Pipeline
**Цель:** Полноценный поиск и генерация ответов.

- [x] Weaviate hybrid search (BM25 + vector, alpha=0.5)
- [x] Reranker (cross-encoder, `cross-encoder/ms-marco-MiniLM-L-6-v2`)
- [x] LiteLLM интеграция (OpenAI gpt-4o-mini по умолчанию)
- [x] Streaming endpoint (`/api/v1/query` → SSE)
- [x] Сохранение истории запросов в PostgreSQL
- [x] Метаданные в ответе: источники, страницы, score

**Статус:** ✅ Завершён (2026-05-06)

---

### Этап 4: Frontend
**Цель:** Полноценный SaaS UI.

- [x] Структура папок `frontend/`
- [x] Auth страницы (login, register)
- [x] Dashboard (статистика: документов, запросов)
- [x] Knowledge Bases (список, создать, удалить)
- [x] Documents (drag & drop upload, список с прогрессом, удалить)
- [x] Chat (streaming ответ, источники, история)
- [x] Admin panel (статусы тенантов, управление)
- [x] `Dockerfile` frontend

**Статус:** ✅ Завершён (2026-05-06)

---

### Этап 5: Полировка и тестирование
**Цель:** Production-ready качество, материал для главы «Тестирование» в дипломе.

- [x] Weaviate smoke-тесты PASSED (6/6): multi-tenancy, hybrid search, filter by doc_id, tenant deletion — 2026-05-06
- [x] Nginx rate limiting + gzip + SSE поддержка (в nginx.conf)
- [x] `.env.example` создан
- [x] Unit-тесты chunker: 7/7 PASSED (`tests/test_chunker.py`) — 2026-05-06
- [x] Unit-тесты процессоров: 11/11 PASSED (`tests/test_processors.py`) — 2026-05-06
- [x] Интеграционные тесты: 15/15 PASSED (`tests/test_integration.py`) — 2026-05-07
  - Auth: register, login, /me, invalid token, wrong password, duplicate email, weak password
  - Collections: create, list, get by id, delete (soft delete → 404), cross-org isolation
  - Health: /health, /api/docs (Swagger), /metrics (Prometheus)
- [x] E2E тест Celery-пайплайна: upload PDF → parse(2 pages) → chunk(2 chunks) → embed(multilingual-e5-large) → index Weaviate → status=completed — 2026-05-07
- [x] RAG query E2E: hybrid search → reranking (cross-encoder) → SSE stream → sources в ответе — 2026-05-07
- [x] Prometheus метрики `/metrics`: `http_requests_total`, `python_info`, 174 метрики — 2026-05-07

**Исправленные bugs при развёртывании:**
- `email-validator` не был в зависимостях (`pydantic[email]`) → добавлен
- `passlib` несовместима с `bcrypt>=4.0` (ValueError в detect_wrap_bug) → заменена прямым `bcrypt`
- Weaviate Dynamic Index требует `ASYNC_INDEXING=true` → добавлено в docker-compose.yml
- RQ-квантайзер не поддерживается для flat-индекса → удалён из flat-конфига (только HNSW использует RQ)
- Nginx кэшировал IP backend при перезапуске контейнера → добавлен `resolver 127.0.0.11`
- `TIMESTAMP WITHOUT TIME ZONE` + timezone-aware datetime → исправлено через `server_default=func.now()`
- Тестовые email-адреса с доменом `.test` отклонялись email-validator → заменены на `.example.com`
- `bcrypt 5.0.0` бросает `ValueError` на строках > 72 байт (JWT refresh-токены) → `hash_token()` переведён на `hashlib.sha256`

**Итог тестирования:**
| Набор тестов | Тесты | Результат |
|-------------|-------|-----------|
| `tests/test_chunker.py` | 7 | ✅ 7/7 PASSED |
| `tests/test_processors.py` | 11 | ✅ 11/11 PASSED |
| `tests/test_integration.py` | 15 | ✅ 15/15 PASSED |
| `tests/smoke_weaviate.py` | 6 | ✅ 6/6 PASSED |
| **Итого** | **39** | **✅ 39/39** |

**Статус:** ✅ Завершён (2026-05-07)

---

### Этап 6: Миграция на API-провайдеры

**Цель:** Убрать локальные модели (sentence-transformers, PyTorch, HuggingFace) и LiteLLM. Весь инференс через OpenAI-совместимые API.

- [x] Удалены `sentence-transformers`, `litellm` из зависимостей
- [x] Добавлен `openai = "^2.35"` как единый клиент для LLM и эмбеддингов
- [x] `EmbeddingService` → `AsyncOpenAI` с батчингом (`EMBEDDING_BATCH_SIZE`)
- [x] `rag_service.py` → `AsyncOpenAI` для LLM стриминга; reranker удалён
- [x] `config.py` → `LLM_API_KEY`, `LLM_API_BASE`, `EMBEDDING_API_KEY`, `EMBEDDING_API_BASE`
- [x] `docker-compose.yml` → новые env-переменные, убран `HF_HOME`
- [x] Удалён `.hf_cache` (2.15 ГБ), добавлен `.dockerignore`
- [x] Все зависимости обновлены до актуальных версий, `poetry.lock` пересоздан
- [x] Исправлен `hash_token` в `security.py` (bcrypt 5.0.0 → SHA-256 для JWT-токенов)

**Статус:** ✅ Завершён (2026-05-07)

---

## Прогресс по этапам

| Этап | Статус | Дата начала | Дата завершения |
|------|--------|------------|----------------|
| 1. Инфраструктура | ✅ | 2026-05-06 | 2026-05-06 |
| 2. Backend Core | ✅ | 2026-05-06 | 2026-05-06 |
| 3. RAG Pipeline | ✅ | 2026-05-06 | 2026-05-06 |
| 4. Frontend | ✅ | 2026-05-06 | 2026-05-06 |
| 5. Тестирование | ✅ | 2026-05-06 | 2026-05-07 |
| 6. Миграция на API | ✅ | 2026-05-07 | 2026-05-07 |

Обозначения: ⬜ не начат · 🔄 в процессе · ✅ завершён

---

## Связь с главами диплома

| Глава диплома | Соответствующий компонент |
|--------------|--------------------------|
| Обзор литературы / RAG | `report_weaviate_multitenancy.md`, архитектурные решения |
| Проектирование системы | Эта схема + компонентные файлы |
| Реализация векторного хранилища | `WEAVIATE.md` + Этап 1 |
| Реализация backend | `BACKEND.md` + Этапы 2-3 |
| Реализация frontend | `FRONTEND.md` + Этап 4 |
| Тестирование | Этап 5 |
| Заключение | Сравнение с предыдущим проектом |
