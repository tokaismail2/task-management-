"""Tests for category CRUD endpoints."""
import pytest

pytestmark = pytest.mark.asyncio


class TestCategories:
    async def test_create_category(self, client, test_user, auth_headers):
        response = await client.post(
            "/api/v1/categories",
            json={"name": "Work", "description": "Work related tasks"},
            headers=auth_headers(test_user),
        )
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "Work"
        assert data["owner_id"] == str(test_user.id)

    async def test_list_categories_only_own(self, client, test_user, test_admin, auth_headers):
        await client.post(
            "/api/v1/categories", json={"name": "Personal"}, headers=auth_headers(test_user)
        )
        await client.post(
            "/api/v1/categories", json={"name": "Admin Cat"}, headers=auth_headers(test_admin)
        )
        response = await client.get("/api/v1/categories", headers=auth_headers(test_user))
        assert response.status_code == 200
        names = [c["name"] for c in response.json()["items"]]
        assert "Personal" in names
        assert "Admin Cat" not in names

    async def test_owner_can_update_own_category(self, client, test_user, auth_headers):
        create_resp = await client.post(
            "/api/v1/categories", json={"name": "Mine"}, headers=auth_headers(test_user)
        )
        category_id = create_resp.json()["id"]

        response = await client.patch(
            f"/api/v1/categories/{category_id}",
            json={"name": "Renamed"},
            headers=auth_headers(test_user),
        )
        assert response.status_code == 200
        assert response.json()["name"] == "Renamed"

    async def test_delete_category(self, client, test_user, auth_headers):
        create_resp = await client.post(
            "/api/v1/categories", json={"name": "ToDelete"}, headers=auth_headers(test_user)
        )
        category_id = create_resp.json()["id"]
        response = await client.delete(f"/api/v1/categories/{category_id}", headers=auth_headers(test_user))
        assert response.status_code == 200
