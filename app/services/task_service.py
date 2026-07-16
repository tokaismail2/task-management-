"""Task service — the core business logic of the application."""
import uuid
from typing import Optional, Sequence, Tuple

from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenException, NotFoundException
from app.core.logging import get_logger
from app.core.redis import CacheService
from app.models.task import Task
from app.models.user import User, UserRole
from app.repositories.task_repository import TaskRepository
from app.schemas.task import TaskCreate, TaskFilterParams, TaskUpdate
from app.services.file_service import FileService
from app.workers.email_tasks import send_task_assigned_email

CACHE_PREFIX = "tasks:list:"
logger = get_logger(__name__)


class TaskService:
    def __init__(self, session: AsyncSession, cache: Optional[CacheService] = None):
        self.session = session
        self.tasks = TaskRepository(session)
        self.cache = cache
        self.file_service = FileService()

    def _assert_can_modify(self, user: User, task: Task) -> None:
        is_owner_or_assignee = task.owner_id == user.id or task.assignee_id == user.id
        if user.role == UserRole.ADMIN:
            return
        if user.role == UserRole.MANAGER:
            return
        if not is_owner_or_assignee:
            raise ForbiddenException("You do not have permission to modify this task")

    async def _invalidate_cache(self) -> None:
        if self.cache:
            await self.cache.delete_prefix(CACHE_PREFIX)

    def _dispatch_assignment_email(self, assignee_id: uuid.UUID, task_title: str) -> None:
        """Fire-and-forget Celery dispatch; broker issues must never fail the request."""
        try:
            send_task_assigned_email.delay(str(assignee_id), task_title)
        except Exception as exc:  # pragma: no cover - resilience
            logger.warning("task_assigned_email_dispatch_failed", assignee_id=str(assignee_id), error=str(exc))

    async def get_or_404(self, task_id: uuid.UUID) -> Task:
        task = await self.tasks.get_with_relations(task_id)
        if not task:
            raise NotFoundException("Task not found")
        return task

    async def assert_can_view(self, user: User, task: Task) -> None:
        if user.role in (UserRole.ADMIN, UserRole.MANAGER):
            return
        if task.owner_id != user.id and task.assignee_id != user.id:
            raise ForbiddenException("You do not have permission to view this task")

    async def search(self, user: User, filters: TaskFilterParams) -> Tuple[Sequence[Task], int]:
        cache_key = None
        if self.cache:
            cache_key = f"{CACHE_PREFIX}{user.id}:{filters.model_dump_json()}"
            cached = await self.cache.get_json(cache_key)
            if cached is not None:
                return cached["items"], cached["total"]

        # Regular users are scoped to tasks they own; managers/admins see all.
        owner_scope = None if user.role in (UserRole.ADMIN, UserRole.MANAGER) else user.id
        items, total = await self.tasks.search(filters, owner_id=owner_scope)

        if self.cache and cache_key:
            from app.schemas.task import TaskRead

            serializable = {
                "items": [TaskRead.model_validate(t).model_dump(mode="json") for t in items],
                "total": total,
            }
            await self.cache.set_json(cache_key, serializable)

        return items, total

    async def create(self, user: User, data: TaskCreate) -> Task:
        task = await self.tasks.create(**data.model_dump(), owner_id=user.id)
        await self.session.commit()
        await self._invalidate_cache()
        task = await self.get_or_404(task.id)

        if task.assignee_id and task.assignee_id != user.id:
            self._dispatch_assignment_email(task.assignee_id, task.title)

        return task

    async def update(self, user: User, task_id: uuid.UUID, data: TaskUpdate) -> Task:
        task = await self.get_or_404(task_id)
        self._assert_can_modify(user, task)

        previous_assignee = task.assignee_id
        update_fields = data.model_dump(exclude_unset=True)
        for key, value in update_fields.items():
            setattr(task, key, value)
        await self.session.flush()
        await self.session.commit()
        await self._invalidate_cache()
        task = await self.get_or_404(task_id)

        if task.assignee_id and task.assignee_id != previous_assignee:
            self._dispatch_assignment_email(task.assignee_id, task.title)

        return task

    async def delete(self, user: User, task_id: uuid.UUID) -> None:
        task = await self.get_or_404(task_id)
        self._assert_can_modify(user, task)
        await self.tasks.delete(task)
        await self.session.commit()
        await self._invalidate_cache()

    async def upload_attachment(self, user: User, task_id: uuid.UUID, file: UploadFile) -> Task:
        task = await self.get_or_404(task_id)
        self._assert_can_modify(user, task)
        path = await self.file_service.save_task_attachment(task_id, file)
        task = await self.tasks.update(task, attachment_path=path)
        await self.session.commit()
        await self._invalidate_cache()
        return await self.get_or_404(task_id)
