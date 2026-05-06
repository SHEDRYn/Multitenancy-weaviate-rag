"""
Интеграционные тесты против реального запущенного backend.
Запуск: pytest tests/test_integration.py -v
Требует: запущенный docker-compose (backend на :8000, postgres, weaviate)
"""
import pytest
import httpx
import uuid

BASE_URL = "http://localhost:8000"


@pytest.fixture(scope="module")
def unique_email():
    return f"test_{uuid.uuid4().hex[:8]}@integration.example.com"


@pytest.fixture(scope="module")
def auth_tokens(unique_email):
    """Регистрирует тестового пользователя и возвращает токены."""
    resp = httpx.post(f"{BASE_URL}/api/v1/auth/register", json={
        "org_name": f"Test Org {uuid.uuid4().hex[:6]}",
        "email": unique_email,
        "password": "integrationpass123",
        "full_name": "Integration Tester",
    })
    assert resp.status_code == 201, f"Register failed: {resp.text}"
    data = resp.json()
    return data["access_token"], data["refresh_token"], data["user"]


class TestAuth:
    def test_register_creates_user_and_org(self, auth_tokens):
        """Регистрация создаёт пользователя с ролью owner и организацию."""
        _, _, user = auth_tokens
        assert user["role"] == "owner"
        assert "organization_id" in user
        assert "organization_name" in user

    def test_login_returns_tokens(self, auth_tokens, unique_email):
        """Логин возвращает access и refresh токены."""
        resp = httpx.post(f"{BASE_URL}/api/v1/auth/login", json={
            "email": unique_email,
            "password": "integrationpass123",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"

    def test_me_returns_profile(self, auth_tokens):
        """GET /me возвращает профиль текущего пользователя."""
        token, _, user = auth_tokens
        resp = httpx.get(
            f"{BASE_URL}/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["email"] == user["email"]
        assert data["role"] == "owner"

    def test_invalid_token_returns_401(self):
        """Невалидный токен → 401."""
        resp = httpx.get(
            f"{BASE_URL}/api/v1/auth/me",
            headers={"Authorization": "Bearer invalid.token.here"},
        )
        assert resp.status_code == 401

    def test_wrong_password_returns_401(self, unique_email):
        """Неверный пароль → 401."""
        resp = httpx.post(f"{BASE_URL}/api/v1/auth/login", json={
            "email": unique_email,
            "password": "wrongpassword",
        })
        assert resp.status_code == 401

    def test_duplicate_email_returns_400(self, auth_tokens, unique_email):
        """Повторная регистрация с тем же email → 400."""
        resp = httpx.post(f"{BASE_URL}/api/v1/auth/register", json={
            "org_name": "Another Org",
            "email": unique_email,
            "password": "anotherpass123",
        })
        assert resp.status_code == 400

    def test_weak_password_returns_422(self, unique_email):
        """Пароль < 8 символов → 422 (validation error)."""
        resp = httpx.post(f"{BASE_URL}/api/v1/auth/register", json={
            "org_name": "Test",
            "email": f"weak_{uuid.uuid4().hex[:6]}@example.com",
            "password": "short",
        })
        assert resp.status_code == 422


class TestCollections:
    @pytest.fixture
    def headers(self, auth_tokens):
        token, _, _ = auth_tokens
        return {"Authorization": f"Bearer {token}"}

    def test_create_collection(self, headers):
        """Создание базы знаний возвращает корректный объект."""
        resp = httpx.post(
            f"{BASE_URL}/api/v1/collections/",
            json={"name": f"Test KB {uuid.uuid4().hex[:6]}", "description": "Integration test KB"},
            headers=headers,
        )
        assert resp.status_code == 201
        data = resp.json()
        assert "id" in data
        assert data["doc_count"] == 0
        assert data["is_active"] is True

    def test_list_collections(self, headers):
        """Список коллекций не пустой после создания."""
        # Создаём одну коллекцию
        httpx.post(
            f"{BASE_URL}/api/v1/collections/",
            json={"name": f"List Test {uuid.uuid4().hex[:6]}"},
            headers=headers,
        )
        resp = httpx.get(f"{BASE_URL}/api/v1/collections/", headers=headers)
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)
        assert len(resp.json()) >= 1

    def test_get_collection_by_id(self, headers):
        """GET /collections/{id} возвращает конкретную коллекцию."""
        create_resp = httpx.post(
            f"{BASE_URL}/api/v1/collections/",
            json={"name": f"Get Test {uuid.uuid4().hex[:6]}"},
            headers=headers,
        )
        kb_id = create_resp.json()["id"]

        resp = httpx.get(f"{BASE_URL}/api/v1/collections/{kb_id}", headers=headers)
        assert resp.status_code == 200
        assert resp.json()["id"] == kb_id

    def test_delete_collection(self, headers):
        """Удалённая коллекция → 404 при повторном запросе."""
        create_resp = httpx.post(
            f"{BASE_URL}/api/v1/collections/",
            json={"name": f"Delete Test {uuid.uuid4().hex[:6]}"},
            headers=headers,
        )
        kb_id = create_resp.json()["id"]

        del_resp = httpx.delete(f"{BASE_URL}/api/v1/collections/{kb_id}", headers=headers)
        assert del_resp.status_code == 204

        get_resp = httpx.get(f"{BASE_URL}/api/v1/collections/{kb_id}", headers=headers)
        assert get_resp.status_code == 404

    def test_cross_org_isolation(self, headers):
        """Коллекция другой организации недоступна."""
        # Создаём второго пользователя
        other_email = f"other_{uuid.uuid4().hex[:8]}@example.com"
        other_reg = httpx.post(f"{BASE_URL}/api/v1/auth/register", json={
            "org_name": "Other Org",
            "email": other_email,
            "password": "otherpass123",
        })
        other_token = other_reg.json()["access_token"]
        other_headers = {"Authorization": f"Bearer {other_token}"}

        # Создаём коллекцию у другого пользователя
        other_kb = httpx.post(
            f"{BASE_URL}/api/v1/collections/",
            json={"name": "Other Org KB"},
            headers=other_headers,
        ).json()["id"]

        # Первый пользователь НЕ должен видеть чужую коллекцию
        resp = httpx.get(f"{BASE_URL}/api/v1/collections/{other_kb}", headers=headers)
        assert resp.status_code == 404, "Cross-org isolation violated!"


class TestHealthAndDocs:
    def test_health_endpoint(self):
        """Health check возвращает 200 OK."""
        resp = httpx.get(f"{BASE_URL}/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"

    def test_openapi_docs_accessible(self):
        """Swagger UI доступен."""
        resp = httpx.get(f"{BASE_URL}/api/docs")
        assert resp.status_code == 200
        assert "swagger" in resp.text.lower()

    def test_prometheus_metrics(self):
        """Prometheus /metrics доступен (может требовать авторизации через nginx)."""
        resp = httpx.get(f"{BASE_URL}/metrics")
        assert resp.status_code == 200
        assert "http_requests_total" in resp.text or "python_" in resp.text
