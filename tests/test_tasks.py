"""Tests for task CRUD, RBAC scoping, and search/filter/sort/pagination."""
import pytest

pytestmark = pytest.mark.asyncio


async def _create_task(client, headers, **overrides):
    payload = {"title": "Sample task", "priority": "medium"}
    payload.update(overrides)
    return await client.post("/api/v1/tasks", json=payload, headers=headers)


class TestTaskCRUD:
    async def test_create_task(self, client, test_user, auth_headers):
        response = await _create_task(client, auth_headers(test_user), title="Write report")
        assert response.status_code == 201
        data = response.json()
        assert data["title"] == "Write report"
        assert data["status"] == "todo"
        assert data["owner"]["id"] == str(test_user.id)

    async def test_get_task(self, client, test_user, auth_headers):
        created = await _create_task(client, auth_headers(test_user))
        task_id = created.json()["id"]
        response = await client.get(f"/api/v1/tasks/{task_id}", headers=auth_headers(test_user))
        assert response.status_code == 200
        assert response.json()["id"] == task_id

    async def test_get_task_not_found(self, client, test_user, auth_headers):
        response = await client.get(
            "/api/v1/tasks/00000000-0000-0000-0000-000000000000", headers=auth_headers(test_user)
        )
        assert response.status_code == 404

    async def test_update_task_status(self, client, test_user, auth_headers):
        created = await _create_task(client, auth_headers(test_user))
        task_id = created.json()["id"]
        response = await client.patch(
            f"/api/v1/tasks/{task_id}/status", json={"status": "in_progress"}, headers=auth_headers(test_user)
        )
        assert response.status_code == 200
        assert response.json()["status"] == "in_progress"

    async def test_delete_task(self, client, test_user, auth_headers):
        created = await _create_task(client, auth_headers(test_user))
        task_id = created.json()["id"]
        response = await client.delete(f"/api/v1/tasks/{task_id}", headers=auth_headers(test_user))
        assert response.status_code == 200
        follow_up = await client.get(f"/api/v1/tasks/{task_id}", headers=auth_headers(test_user))
        assert follow_up.status_code == 404


class TestTaskRBAC:
    async def test_regular_user_only_sees_own_tasks(self, client, test_user, test_admin, auth_headers):
        await _create_task(client, auth_headers(test_user), title="User's task")
        await _create_task(client, auth_headers(test_admin), title="Admin's task")

        response = await client.get("/api/v1/tasks", headers=auth_headers(test_user))
        titles = [t["title"] for t in response.json()["items"]]
        assert "User's task" in titles
        assert "Admin's task" not in titles

    async def test_admin_sees_all_tasks(self, client, test_user, test_admin, auth_headers):
        await _create_task(client, auth_headers(test_user), title="User's task")
        await _create_task(client, auth_headers(test_admin), title="Admin's task")

        response = await client.get("/api/v1/tasks", headers=auth_headers(test_admin))
        titles = [t["title"] for t in response.json()["items"]]
        assert "User's task" in titles
        assert "Admin's task" in titles

    async def test_user_cannot_view_others_task(self, client, test_user, test_admin, auth_headers):
        created = await _create_task(client, auth_headers(test_admin), title="Admin only")
        task_id = created.json()["id"]
        response = await client.get(f"/api/v1/tasks/{task_id}", headers=auth_headers(test_user))
        assert response.status_code == 403


class TestTaskSearchFilterSortPagination:
    async def test_search_by_title(self, client, test_user, auth_headers):
        await _create_task(client, auth_headers(test_user), title="Buy groceries")
        await _create_task(client, auth_headers(test_user), title="Write blog post")

        response = await client.get(
            "/api/v1/tasks", params={"search": "groceries"}, headers=auth_headers(test_user)
        )
        items = response.json()["items"]
        assert len(items) == 1
        assert items[0]["title"] == "Buy groceries"

    async def test_filter_by_priority(self, client, test_user, auth_headers):
        await _create_task(client, auth_headers(test_user), title="Low prio", priority="low")
        await _create_task(client, auth_headers(test_user), title="Urgent one", priority="urgent")

        response = await client.get(
            "/api/v1/tasks", params={"priority": "urgent"}, headers=auth_headers(test_user)
        )
        items = response.json()["items"]
        assert len(items) == 1
        assert items[0]["title"] == "Urgent one"

    async def test_sort_by_title_ascending(self, client, test_user, auth_headers):
        await _create_task(client, auth_headers(test_user), title="Zebra")
        await _create_task(client, auth_headers(test_user), title="Alpha")

        response = await client.get(
            "/api/v1/tasks", params={"sort_by": "title", "order": "asc"}, headers=auth_headers(test_user)
        )
        titles = [t["title"] for t in response.json()["items"]]
        assert titles.index("Alpha") < titles.index("Zebra")

    async def test_pagination(self, client, test_user, auth_headers):
        for i in range(5):
            await _create_task(client, auth_headers(test_user), title=f"Task {i}")

        response = await client.get(
            "/api/v1/tasks", params={"page": 1, "size": 2}, headers=auth_headers(test_user)
        )
        data = response.json()
        assert len(data["items"]) == 2
        assert data["total"] == 5
        assert data["pages"] == 3
