"""Task repository — data access for the Task entity, including the
search/filter/sort/pagination query builder used by the listing endpoint."""
import uuid
from typing import Optional, Sequence, Tuple

from sqlalchemy import String, and_, cast, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models.task import Task
from app.repositories.base import BaseRepository
from app.schemas.task import SortOrder, TaskFilterParams, TaskSortField


class TaskRepository(BaseRepository[Task]):
    def __init__(self, session: AsyncSession):
        super().__init__(session, Task)

    def _eager(self, stmt):
        return stmt.options(joinedload(Task.owner), joinedload(Task.assignee), joinedload(Task.category))

    async def get_with_relations(self, id_: uuid.UUID) -> Optional[Task]:
        stmt = self._eager(select(Task).where(Task.id == id_))
        result = await self.session.execute(stmt)
        return result.unique().scalar_one_or_none()

    def _apply_filters(self, stmt, filters: TaskFilterParams, *, owner_id: Optional[uuid.UUID] = None):
        conditions = []
        if owner_id is not None:
            conditions.append(Task.owner_id == owner_id)
        if filters.search:
            pattern = f"%{filters.search.lower()}%"
            conditions.append(
                or_(
                    func.lower(Task.title).like(pattern),
                    func.lower(cast(Task.description, String)).like(pattern),
                )
            )
        if filters.status:
            conditions.append(Task.status == filters.status)
        if filters.priority:
            conditions.append(Task.priority == filters.priority)
        if filters.category_id:
            conditions.append(Task.category_id == filters.category_id)
        if filters.assignee_id:
            conditions.append(Task.assignee_id == filters.assignee_id)
        if filters.due_before:
            conditions.append(Task.due_date <= filters.due_before)
        if filters.due_after:
            conditions.append(Task.due_date >= filters.due_after)

        if conditions:
            stmt = stmt.where(and_(*conditions))
        return stmt

    def _apply_sort(self, stmt, filters: TaskFilterParams):
        sort_column_map = {
            TaskSortField.CREATED_AT: Task.created_at,
            TaskSortField.DUE_DATE: Task.due_date,
            TaskSortField.PRIORITY: Task.priority,
            TaskSortField.TITLE: Task.title,
        }
        column = sort_column_map[filters.sort_by]
        return stmt.order_by(column.asc() if filters.order == SortOrder.ASC else column.desc())

    async def search(
        self, filters: TaskFilterParams, *, owner_id: Optional[uuid.UUID] = None
    ) -> Tuple[Sequence[Task], int]:
        """Returns (items, total_count) applying search/filter/sort/pagination.

        owner_id restricts results to a specific user's tasks (used for RBAC
        scoping — regular users only see their own tasks); pass None for
        admins/managers to search across all tasks.
        """
        base_stmt = select(Task)
        base_stmt = self._apply_filters(base_stmt, filters, owner_id=owner_id)

        count_stmt = select(func.count()).select_from(base_stmt.subquery())
        total = (await self.session.execute(count_stmt)).scalar_one()

        stmt = self._eager(base_stmt)
        stmt = self._apply_sort(stmt, filters)
        stmt = stmt.offset((filters.page - 1) * filters.size).limit(filters.size)

        result = await self.session.execute(stmt)
        items = result.unique().scalars().all()
        return items, total
