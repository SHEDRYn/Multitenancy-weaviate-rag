# RAG Knowledge Base — SaaS-система для работы с документами через LLM

**Дипломная работа:** «Разработка функционала базы знаний для большой языковой модели с помощью RAG-системы»

SaaS-платформа, позволяющая организациям загружать документы (PDF, DOCX, TXT) и задавать вопросы по ним через языковую модель. Поиск выполняется с помощью RAG (Retrieval-Augmented Generation): документы разбиваются на чанки, индексируются в векторной базе, при запросе релевантные чанки передаются как контекст в LLM.

---

## Архитектура

```
Пользователь → Nginx (:80)
                 ├── /          → Frontend  (React/Vite :3000)
                 ├── /api/*     → Backend   (FastAPI :8000)
                 └── /metrics   → Backend   (Prometheus)

Backend ──→ PostgreSQL  (:5432)  — метаданные: пользователи, документы, история
         ──→ Weaviate   (:8080)  — векторы чанков, multi-tenancy
         ──→ Redis      (:6379)  — брокер Celery
         
Celery Worker ──→ (обработка документов в фоне)
Celery Beat   ──→ (периодические задачи: управление тенантами)
```

### Контейнеры Docker

| Контейнер | Образ | Назначение |
|-----------|-------|-----------|
| `rag_weaviate` | `weaviate:1.35.0` | Векторное хранилище с multi-tenancy |
| `rag_postgres` | `postgres:18-alpine` | Реляционные данные и метаданные |
| `rag_redis` | `redis:alpine` | Брокер очереди задач Celery |
| `rag_backend` | Кастомный (Python 3.12) | FastAPI REST API + RAG pipeline |
| `rag_celery` | Кастомный (Python 3.12) | Воркер обработки документов |
| `rag_celery_beat` | Кастомный (Python 3.12) | Планировщик периодических задач |
| `rag_frontend` | Кастомный (Node 20) | React SPA |
| `rag_nginx` | `nginx:alpine` | Reverse proxy |

---

## Ключевые технические решения

### Weaviate: векторное хранилище

**Multi-tenancy (один шард на организацию)**

Каждая организация получает отдельный шард Weaviate — тенант с именем `org_{uuid}`. Это обеспечивает:
- Полную изоляцию данных (данные одного клиента физически отделены от другого)
- Дешёвое удаление (удалить тенант = освободить файлы, без влияния на соседей)
- Масштабируемость до миллионов тенантов (один шард схемы, а не отдельная коллекция)

Альтернатива — filter-подход (один индекс, фильтр по `tenant_id`) — отвергнута: HNSW-граф обходит 100% данных при запросе к 1% тенанта, удаление неактивных пользователей деградирует производительность для остальных.

**Dynamic Index (Flat → HNSW)**

Weaviate автоматически выбирает тип индекса по размеру тенанта:
- До 10 000 объектов — Flat index (SSD, без RAM-overhead)
- Свыше 10 000 объектов — HNSW (граф в RAM, максимальная скорость поиска)

Новые клиенты начинают с нуля документов — держать HNSW для тенанта с 10 документами расточительно. Dynamic index решает это автоматически, требует `ASYNC_INDEXING=true`.

**RQ 8-bit quantization (HNSW)**

Применяется к HNSW-индексу для сжатия векторов:
- 4× сжатие памяти
- Сохранение 98–99% recall (по сравнению с оригинальными float32)
- Не требует фазы обучения (в отличие от PQ)
- SIMD-ускоренные вычисления на CPU

**Tenant States**

Неактивные тенанты автоматически переводятся в экономичные состояния:
- `ACTIVE` — в RAM/SSD, мгновенный доступ
- `INACTIVE` — только SSD, реактивация за сотни мс (> 7 дней без запросов)
- `OFFLOADED` — S3, реактивация за секунды (> 30 дней без запросов)

### Embedding: OpenAI-совместимый API

Эмбеддинги генерируются через внешний API (`/embeddings` endpoint, OpenAI-совместимый формат):
- Настраивается через `EMBEDDING_MODEL`, `EMBEDDING_API_KEY`, `EMBEDDING_API_BASE`
- `EMBEDDING_API_BASE` пустая → дефолтный OpenAI; любой OpenAI-like провайдер через `base_url`
- Документные чанки отправляются пачками (`EMBEDDING_BATCH_SIZE`, по умолчанию 512)
- Префиксы `"query: "` / `"passage: "` сохранены для совместимости с e5-семейством моделей

### Chunking: RecursiveCharacterTextSplitter

Параметры: `chunk_size=512` токенов, `chunk_overlap=50` токенов.

Разделители по приоритету: `\n\n` → `\n` → `.` → `!` → `?` → ` `. Стратегия сохраняет семантические границы (сначала пробует разбить по абзацам, затем по предложениям).

### Hybrid Search (BM25 + Vector)

`alpha=0.5` — равный вес между BM25 (ключевые слова) и векторным поиском:
- BM25 хорошо работает для терминологии, аббревиатур, точных фраз
- Векторный поиск — для семантически близких формулировок
- Комбинация даёт лучший recall, чем каждый метод по отдельности

Запрашивается топ-5 результатов напрямую из Weaviate.

### LLM: OpenAI-совместимый API

Ответы генерируются через `openai.AsyncOpenAI` с поддержкой `base_url`:
- Настраивается через `LLM_MODEL`, `LLM_API_KEY`, `LLM_API_BASE`
- `LLM_API_BASE` пустая → дефолтный OpenAI; кастомные провайдеры (Ollama, LiteLLM-proxy и др.) через `base_url`
- По умолчанию `gpt-4o-mini`

### SSE Streaming

Ответ LLM стримится через Server-Sent Events (SSE). Клиент получает события двух типов:
- `{"type": "chunk", "content": "..."}` — фрагменты текста ответа
- `{"type": "sources", "sources": [...]}` — список источников с doc_id, filename, page, score

### Celery: асинхронная обработка документов

Пайплайн после загрузки файла:
1. `parsing` — PDF/DOCX/TXT → plain text + номера страниц
2. `chunking` — RecursiveCharacterTextSplitter
3. `embedding` — OpenAI-совместимый API → float32 векторы (батчами по EMBEDDING_BATCH_SIZE)
4. `indexing` — batch insert в Weaviate (тенант `org_{org_id}`)
5. `completed` — обновить `documents.status`, `chunk_count` в PostgreSQL

Статус отслеживается через `GET /api/v1/documents/{id}/status` с логами каждого этапа.

### JWT + Refresh Token Rotation

- `access_token`: 30 минут, Bearer в заголовке
- `refresh_token`: 30 дней, хранится в httpOnly cookie, ротация при использовании
- Пароли: bcrypt (прямая библиотека, без passlib — несовместимость с bcrypt≥4.0)

---

## API Endpoints

### Auth `/api/v1/auth`

| Метод | Путь | Описание |
|-------|------|---------|
| POST | `/register` | Регистрация → создаёт Organization + User + тенант Weaviate |
| POST | `/login` | Вход → access_token + refresh_token |
| POST | `/refresh` | Ротация токенов |
| POST | `/logout` | Отзыв refresh-токена |
| GET | `/me` | Профиль текущего пользователя |

### Knowledge Bases `/api/v1/collections`

| Метод | Путь | Описание |
|-------|------|---------|
| GET | `/` | Список баз знаний организации |
| POST | `/` | Создать базу знаний |
| GET | `/{id}` | Детали (doc_count, total_chunks) |
| PUT | `/{id}` | Обновить имя/описание |
| DELETE | `/{id}` | Soft-delete + удалить чанки из Weaviate |

### Documents `/api/v1/documents`

| Метод | Путь | Описание |
|-------|------|---------|
| POST | `/upload` | Загрузить файл(ы) → 202 + {doc_id, task_id} |
| GET | `/` | Список документов (фильтр по kb_id) |
| GET | `/{id}/status` | Статус обработки + логи этапов |
| DELETE | `/{id}` | Удалить документ + чанки из Weaviate |

### Query `/api/v1/query`

| Метод | Путь | Описание |
|-------|------|---------|
| POST | `/` | RAG запрос → SSE stream (chunks + sources) |
| GET | `/history` | История запросов организации |

### Admin `/api/v1/admin`

| Метод | Путь | Описание |
|-------|------|---------|
| GET | `/tenants` | Статусы всех тенантов (роли: owner, admin) |
| POST | `/tenants/{org_id}/activate` | Активировать тенант |
| POST | `/tenants/{org_id}/deactivate` | Деактивировать тенант |

### Системные

| Путь | Описание |
|------|---------|
| `GET /health` | Health check → `{"status": "ok"}` |
| `GET /metrics` | Prometheus метрики (174+ метрики) |
| `GET /api/docs` | Swagger UI |

---

## PostgreSQL: схема данных

```
organizations ──< users
     │
     ├──< knowledge_bases ──< documents ──< processing_logs
     │
     └──< query_history
```

### Таблицы

**`organizations`** — арендатор системы. Связан с тенантом `org_{id}` в Weaviate.

**`users`** — пользователи организации. Роли: `owner`, `admin`, `member`.

**`refresh_tokens`** — хранение SHA-256 хэшей refresh-токенов.

**`knowledge_bases`** — именованные коллекции документов. Денормализованные счётчики `doc_count`, `total_chunks` для быстрого отображения.

**`documents`** — метаданные файлов. Поле `status`: `pending → processing → completed / failed`. Связь с Weaviate через `doc_id`.

**`processing_logs`** — лог этапов обработки (parsing, chunking, embedding, indexing, completed).

**`query_history`** — история RAG-запросов. Поля: `query`, `answer`, `sources` (JSONB), `latency_ms`, `llm_model`.

Миграции управляются через Alembic (async, `asyncpg`).

---

## Backend: структура проекта

```
backend/
├── app/
│   ├── api/v1/
│   │   ├── auth.py           # Аутентификация и авторизация
│   │   ├── collections.py    # CRUD баз знаний
│   │   ├── documents.py      # Загрузка и управление документами
│   │   ├── query.py          # RAG endpoint (SSE)
│   │   ├── history.py        # История запросов
│   │   └── admin.py          # Управление тенантами
│   ├── core/
│   │   ├── config.py         # Pydantic Settings
│   │   ├── security.py       # JWT + bcrypt
│   │   ├── logging.py        # structlog
│   │   └── deps.py           # FastAPI dependency injection
│   ├── models/               # SQLAlchemy 2.0 ORM
│   ├── schemas/              # Pydantic v2 schemas
│   ├── services/
│   │   ├── weaviate_client.py    # Singleton клиент v4 (gRPC)
│   │   ├── weaviate_init.py      # Инициализация схемы коллекции
│   │   ├── tenant_service.py     # Управление тенантами
│   │   ├── tenant_controller.py  # Авто-деактивация тенантов (Celery Beat)
│   │   ├── embedding_service.py  # OpenAI-совместимый embeddings API (singleton)
│   │   ├── rag_service.py        # Полный RAG pipeline
│   │   └── document_service.py   # CRUD метаданных документов
│   ├── processors/
│   │   ├── base.py           # ParsedChunk dataclass
│   │   ├── pdf_processor.py  # PyMuPDF
│   │   ├── docx_processor.py # python-docx
│   │   ├── txt_processor.py  # chardet (авто-кодировка)
│   │   └── chunker.py        # RecursiveCharacterTextSplitter
│   └── worker/
│       ├── celery_app.py     # Конфигурация Celery + beat_schedule
│       └── tasks.py          # process_document, manage_tenant_states
├── alembic/                  # Миграции БД
├── tests/
│   ├── test_chunker.py       # 7 unit-тестов
│   ├── test_processors.py    # 11 unit-тестов
│   ├── test_integration.py   # 15 интеграционных тестов
│   └── smoke_weaviate.py     # 6 smoke-тестов Weaviate
├── Dockerfile
└── pyproject.toml
```

---

## Frontend: стек и экраны

**Стек:** React 19, TypeScript 5, Vite 6, Tailwind CSS 4, shadcn/ui, Zustand, TanStack Query, React Hook Form + Zod, Axios, `@microsoft/fetch-event-source`

### Экраны

| Маршрут | Описание |
|---------|---------|
| `/login`, `/register` | Аутентификация |
| `/dashboard` | Статистика: документы, запросы, статус тенанта |
| `/collections` | Список баз знаний, создание, удаление |
| `/collections/:id/documents` | Drag & drop загрузка, список с polling статуса |
| `/collections/:id/chat` | RAG чат: streaming ответ + карточки источников |
| `/admin` | Таблица тенантов, управление состояниями |

**Архитектурные решения:**
- `access_token` в памяти (не localStorage — защита от XSS)
- `refresh_token` в httpOnly cookie
- Silent refresh через Axios interceptor при 401
- Polling статуса документа через TanStack Query `refetchInterval`
- SSE streaming через `fetchEventSource`

---

## Тестирование

### Результаты (39/39 тестов ✅)

| Файл | Тестов | Результат |
|------|--------|-----------|
| `tests/test_chunker.py` | 7 | ✅ PASSED |
| `tests/test_processors.py` | 11 | ✅ PASSED |
| `tests/test_integration.py` | 15 | ✅ PASSED |
| `tests/smoke_weaviate.py` | 6 | ✅ PASSED |

### Unit-тесты (test_chunker.py)

- Длинный текст разбивается на ≥2 чанка
- Короткий текст — один чанк
- Ключевые слова сохраняются в чанках
- Пустая страница → пустой список
- `chunk_index` монотонно возрастает по всем страницам
- Номер страницы из ParsedChunk сохраняется в чанке
- Соседние чанки имеют перекрытие (overlap)

### Unit-тесты (test_processors.py)

**PDFProcessor (PyMuPDF):** возвращает список ParsedChunk, 1-based номера страниц, правильный текст, непустые страницы, `source == filename`, `application/pdf` в supported_mime_types.

**TXTProcessor (chardet):** один чанк на файл, правильное содержимое, пустой файл → `[]`, обнаружение UTF-8, обнаружение CP1251.

### Интеграционные тесты (test_integration.py)

Против живого `http://localhost:8000`:

**Auth (7 тестов):** register создаёт user с ролью owner и organization_id; login возвращает токены; /me возвращает профиль; невалидный токен → 401; неверный пароль → 401; дублирующийся email → 400; слабый пароль → 422.

**Collections (5 тестов):** создание с doc_count=0; список не пустой; GET по id; DELETE → 404 при повторном запросе; cross-org isolation (чужая коллекция → 404).

**Health (3 теста):** /health → 200; /api/docs → Swagger UI; /metrics → Prometheus.

### Smoke-тесты Weaviate (smoke_weaviate.py)

Создание тенанта → вставка объекта → hybrid search с фильтром → overfetch и ранжирование → проверка multi-tenancy изоляции → удаление тенанта.

### Запуск тестов

```bash
# Unit-тесты и интеграционные (требуется запущенный docker-compose)
docker compose exec backend pytest tests/ -v

# Только unit-тесты (без живого бэкенда)
docker compose exec backend pytest tests/test_chunker.py tests/test_processors.py -v

# Smoke-тест Weaviate
docker compose exec backend python tests/smoke_weaviate.py
```

---

## Запуск проекта

### Требования

- Docker Desktop (с WSL2 backend для Windows)
- 4+ ГБ RAM (локальные модели не используются)
- API-ключи для LLM и Embedding провайдеров (OpenAI или совместимые)

### Быстрый старт

```bash
# 1. Скопировать и заполнить переменные окружения
cp .env.example .env
# Обязательно заполнить: POSTGRES_PASSWORD, WEAVIATE_API_KEY, SECRET_KEY, LLM_API_KEY, EMBEDDING_API_KEY

# 2. Запустить все контейнеры
docker compose up -d

# 3. Дождаться готовности (30-60 сек)
docker compose ps

# 4. Применить миграции БД
docker compose exec backend alembic upgrade head

# 5. Открыть приложение
# http://localhost         — фронтенд
# http://localhost/api/docs — Swagger UI
# http://localhost:8000/health — health check
```

### Переменные окружения (.env)

```env
# PostgreSQL
POSTGRES_PASSWORD=your-strong-password

# Weaviate
WEAVIATE_API_KEY=your-weaviate-api-key

# JWT (256-bit случайная строка)
SECRET_KEY=your-256-bit-secret-key

# LLM (OpenAI-совместимый)
LLM_API_KEY=sk-...
LLM_MODEL=gpt-4o-mini
# LLM_API_BASE=            # пусто = OpenAI; кастомный провайдер: https://my-proxy/v1

# Embedding (OpenAI-совместимый /embeddings)
EMBEDDING_API_KEY=sk-...
EMBEDDING_MODEL=text-embedding-3-small
# EMBEDDING_API_BASE=      # пусто = OpenAI; кастомный провайдер: https://my-proxy/v1
# EMBEDDING_BATCH_SIZE=512

# Опционально
MAX_FILE_SIZE_MB=50
CHUNK_SIZE=512
CHUNK_OVERLAP=50
```

### Первый вход

1. Открыть `http://localhost`
2. Нажать «Зарегистрироваться» — ввести название организации, email, пароль
3. Создать базу знаний
4. Загрузить PDF/DOCX/TXT документ (дождаться статуса `completed`)
5. Перейти в чат и задать вопрос

---

## Известные ограничения

- **LLM/Embedding API:** требуются действующие ключи (`LLM_API_KEY`, `EMBEDDING_API_KEY`). При невалидном ключе ошибка стримируется клиенту.
- **Смена модели эмбеддинга:** изменение `EMBEDDING_MODEL` после первой индексации требует пересоздания Weaviate-коллекции (несовместимые размерности векторов).
- **Tenant Offload:** состояние `OFFLOADED` требует настройки AWS S3 в Weaviate (enterprise-функция).

---

## Исправленные баги при развёртывании

| Проблема | Решение |
|---------|---------|
| `email-validator` не установлен | Добавлен в `pyproject.toml` как `email-validator = "^2.2"` |
| `passlib` несовместима с `bcrypt>=4.0` (ValueError в detect_wrap_bug) | Заменена прямым `import bcrypt` |
| Weaviate Dynamic Index: `422 async indexing required` | Добавлено `ASYNC_INDEXING: "true"` в docker-compose.yml |
| RQ quantizer на flat-индексе: `quantizer not initialized` | RQ поддерживается только для HNSW; удалён из flat-конфига |
| Nginx 502 после перезапуска backend | Добавлен `resolver 127.0.0.11 valid=10s;` в nginx.conf |
| `TIMESTAMP WITHOUT TIME ZONE` + timezone-aware datetime | Заменено на `server_default=func.now()` во всех моделях |
| Email-домен `.test` отклоняется email-validator | В тестах используется `@example.com` |

---

## Стек технологий

| Категория | Технология | Версия |
|-----------|-----------|--------|
| Векторная БД | Weaviate | 1.35.0 |
| Реляционная БД | PostgreSQL | 18 |
| Message broker | Redis | alpine |
| Backend framework | FastAPI | 0.115+ |
| ORM | SQLAlchemy | 2.0 (async) |
| Миграции | Alembic | 1.14+ |
| Task queue | Celery | 5.6+ |
| Embedding / LLM client | openai (AsyncOpenAI) | 2.35+ |
| PDF processing | PyMuPDF (fitz) | 1.25+ |
| Text splitting | langchain-text-splitters | 1.1+ |
| Encoding detect | chardet | 7.4+ |
| Auth | python-jose + bcrypt | — |
| Logging | structlog | 24.4+ |
| Metrics | prometheus-fastapi-instrumentator | 7.0+ |
| Frontend | React + TypeScript | 19 + 5.7 |
| Build tool | Vite | 6 |
| UI | shadcn/ui + Tailwind CSS | — |
| State | Zustand + TanStack Query | 5 |
| Proxy | Nginx | alpine |
| Runtime | Python 3.12, Node 20 | — |
| Containers | Docker Compose | — |
