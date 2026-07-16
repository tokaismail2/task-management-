"""Tests for comment endpoints, nested under tasks."""
import pytest

pytestmark = pytest.mark.asyncio


class TestComments:
    async def test_create_and_list_comments(self, client, test_user, auth_headers):
        task_resp = await client.post(
            "/api/v1/tasks", json={"title": "Task with comments"}, headers=auth_headers(test_user)
        )
        task_id = task_resp.json()["id"]

        create_resp = await client.post(
            f"/api/v1/tasks/{task_id}/comments",
            json={"content": "First comment"},
            headers=auth_headers(test_user),
        )
        assert create_resp.status_code == 201
        assert create_resp.json()["content"] == "First comment"

        list_resp = await client.get(
            f"/api/v1/tasks/{task_id}/comments", headers=auth_headers(test_user)
        )
        assert list_resp.status_code == 200
        assert len(list_resp.json()) == 1

    async def test_update_comment_by_author(self, client, test_user, auth_headers):
        task_resp = await client.post(
            "/api/v1/tasks", json={"title": "Task"}, headers=auth_headers(test_user)
        )
        task_id = task_resp.json()["id"]
        comment_resp = await client.post(
            f"/api/v1/tasks/{task_id}/comments",
            json={"content": "Original"},
            headers=auth_headers(test_user),
        )
        comment_id = comment_resp.json()["id"]

        update_resp = await client.patch(
            f"/api/v1/comments/{comment_id}",
            json={"content": "Edited"},
            headers=auth_headers(test_user),
        )
        assert update_resp.status_code == 200
        assert update_resp.json()["content"] == "Edited"

    async def test_delete_comment(self, client, test_user, auth_headers):
        task_resp = await client.post(
            "/api/v1/tasks", json={"title": "Task"}, headers=auth_headers(test_user)
        )
        task_id = task_resp.json()["id"]
        comment_resp = await client.post(
            f"/api/v1/tasks/{task_id}/comments",
            json={"content": "To delete"},
            headers=auth_headers(test_user),
        )
        comment_id = comment_resp.json()["id"]

        delete_resp = await client.delete(
            f"/api/v1/comments/{comment_id}", headers=auth_headers(test_user)
        )
        assert delete_resp.status_code == 200

        list_resp = await client.get(
            f"/api/v1/tasks/{task_id}/comments", headers=auth_headers(test_user)
        )
        assert len(list_resp.json()) == 0

    async def test_other_user_cannot_view_comments_of_inaccessible_task(
        self, client, test_user, test_admin, auth_headers
    ):
        task_resp = await client.post(
            "/api/v1/tasks", json={"title": "Admin task"}, headers=auth_headers(test_admin)
        )
        task_id = task_resp.json()["id"]
        response = await client.get(
            f"/api/v1/tasks/{task_id}/comments", headers=auth_headers(test_user)
        )
        assert response.status_code == 403
