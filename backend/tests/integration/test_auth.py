import pytest
from httpx import AsyncClient
from unittest.mock import patch


@pytest.mark.asyncio
async def test_register_creates_user_and_tenant(client: AsyncClient):
    """Регистрация создаёт организацию, пользователя и тенант Weaviate."""
    with patch("app.api.v1.auth.create_tenant") as mock_create_tenant:
        response = await client.post("/api/v1/auth/register", json={
            "org_name": "Test Organization",
            "email": "test@example.com",
            "password": "securepassword123",
            "full_name": "Test User",
        })

    assert response.status_code == 201
    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["user"]["email"] == "test@example.com"
    assert data["user"]["role"] == "owner"
    mock_create_tenant.assert_called_once()


@pytest.mark.asyncio
async def test_login_returns_tokens(client: AsyncClient):
    """Успешный вход возвращает access и refresh токены."""
    with patch("app.api.v1.auth.create_tenant"):
        await client.post("/api/v1/auth/register", json={
            "org_name": "Login Org",
            "email": "login@example.com",
            "password": "password123",
        })

    response = await client.post("/api/v1/auth/login", json={
        "email": "login@example.com",
        "password": "password123",
    })

    assert response.status_code == 200
    data = response.json()
    assert data["token_type"] == "bearer"
    assert len(data["access_token"]) > 10


@pytest.mark.asyncio
async def test_login_wrong_password_returns_401(client: AsyncClient):
    """Неверный пароль → 401."""
    with patch("app.api.v1.auth.create_tenant"):
        await client.post("/api/v1/auth/register", json={
            "org_name": "Org",
            "email": "wrong@example.com",
            "password": "correctpassword",
        })

    response = await client.post("/api/v1/auth/login", json={
        "email": "wrong@example.com",
        "password": "wrongpassword",
    })
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_protected_endpoint_requires_token(client: AsyncClient):
    """Эндпоинт без токена → 403."""
    response = await client.get("/api/v1/collections/")
    assert response.status_code in (401, 403)
