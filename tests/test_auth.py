"""Tests for authentication endpoints."""
import pytest

pytestmark = pytest.mark.asyncio


class TestAuth:
    async def test_register_success(self, client):
        response = await client.post(
            "/api/v1/auth/register",
            json={"email": "new@example.com", "full_name": "New User", "password": "StrongPass123"},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["email"] == "new@example.com"
        assert data["role"] == "user"
        assert "hashed_password" not in data

    async def test_register_duplicate_email(self, client, test_user):
        response = await client.post(
            "/api/v1/auth/register",
            json={"email": test_user.email, "full_name": "Dup", "password": "StrongPass123"},
        )
        assert response.status_code == 409

    async def test_login_success(self, client, test_user):
        response = await client.post(
            "/api/v1/auth/login",
            json={"email": test_user.email, "password": "StrongPass123"},
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data

    async def test_login_wrong_password(self, client, test_user):
        response = await client.post(
            "/api/v1/auth/login",
            json={"email": test_user.email, "password": "WrongPassword"},
        )
        assert response.status_code == 401

    async def test_refresh_token(self, client, test_user):
        login_resp = await client.post(
            "/api/v1/auth/login",
            json={"email": test_user.email, "password": "StrongPass123"},
        )
        refresh_token = login_resp.json()["refresh_token"]
        response = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
        assert response.status_code == 200
        assert "access_token" in response.json()

    async def test_me_requires_auth(self, client):
        response = await client.get("/api/v1/auth/me")
        assert response.status_code == 401

    async def test_me_with_valid_token(self, client, test_user, auth_headers):
        response = await client.get("/api/v1/auth/me", headers=auth_headers(test_user))
        assert response.status_code == 200
        assert response.json()["email"] == test_user.email
