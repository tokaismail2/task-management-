"""Comment repository — data access for the Comment entity."""
import uuid
from typing import Sequence

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models.comment import Comment
from app.repositories.base import BaseRepository


class CommentRepository(BaseRepository[Comment]):
    def __init__(self, session: AsyncSession):
        super().__init__(session, Comment)

    async def list_by_task(self, task_id: uuid.UUID, skip: int = 0, limit: int = 100) -> Sequence[Comment]:
        stmt = (
            select(Comment)
            .where(Comment.task_id == task_id)
            .options(joinedload(Comment.author))
            .order_by(Comment.created_at.asc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return result.unique().scalars().all()

    async def count_by_task(self, task_id: uuid.UUID) -> int:
        result = await self.session.execute(
            select(func.count()).select_from(Comment).where(Comment.task_id == task_id)
        )
        return result.scalar_one()

    async def get_with_author(self, id_: uuid.UUID) -> Comment | None:
        stmt = select(Comment).where(Comment.id == id_).options(joinedload(Comment.author))
        result = await self.session.execute(stmt)
        return result.unique().scalar_one_or_none()
