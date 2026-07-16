"""Comment service — comments are always scoped to a parent task."""
import uuid
from typing import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenException, NotFoundException
from app.models.comment import Comment
from app.models.user import User, UserRole
from app.repositories.comment_repository import CommentRepository
from app.schemas.comment import CommentCreate, CommentUpdate
from app.services.task_service import TaskService


class CommentService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.comments = CommentRepository(session)
        self.task_service = TaskService(session)

    async def get_or_404(self, comment_id: uuid.UUID) -> Comment:
        comment = await self.comments.get_with_author(comment_id)
        if not comment:
            raise NotFoundException("Comment not found")
        return comment

    async def list_for_task(self, user: User, task_id: uuid.UUID) -> Sequence[Comment]:
        task = await self.task_service.get_or_404(task_id)
        await self.task_service.assert_can_view(user, task)
        return await self.comments.list_by_task(task_id)

    async def create(self, user: User, task_id: uuid.UUID, data: CommentCreate) -> Comment:
        task = await self.task_service.get_or_404(task_id)
        await self.task_service.assert_can_view(user, task)
        comment = await self.comments.create(content=data.content, task_id=task_id, user_id=user.id)
        await self.session.commit()
        return await self.get_or_404(comment.id)

    def _assert_can_modify(self, user: User, comment: Comment) -> None:
        if user.role != UserRole.ADMIN and comment.user_id != user.id:
            raise ForbiddenException("You may only modify your own comments")

    async def update(self, user: User, comment_id: uuid.UUID, data: CommentUpdate) -> Comment:
        comment = await self.get_or_404(comment_id)
        self._assert_can_modify(user, comment)
        comment = await self.comments.update(comment, content=data.content)
        await self.session.commit()
        return await self.get_or_404(comment.id)

    async def delete(self, user: User, comment_id: uuid.UUID) -> None:
        comment = await self.get_or_404(comment_id)
        self._assert_can_modify(user, comment)
        await self.comments.delete(comment)
        await self.session.commit()
