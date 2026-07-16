"""Task endpoints — CRUD plus search/filter/sort/pagination and attachments."""
import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_cache, get_current_active_user
from app.core.redis import CacheService
from app.db.session import get_db
from app.models.task import TaskPriority, TaskStatus
from app.models.user import User
from app.schemas.common import Message, PaginatedResponse
from app.schemas.task import (
    SortOrder,
    TaskCreate,
    TaskFilterParams,
    TaskRead,
    TaskSortField,
    TaskStatusUpdate,
    TaskUpdate,
)
from app.services.task_service import TaskService
from app.utils.pagination import paginate

router = APIRouter(prefix="/tasks", tags=["Tasks"])


@router.get("", response_model=PaginatedResponse[TaskRead])
async def list_tasks(
    search: Optional[str] = Query(default=None, description="Search in title/description"),
    status_filter: Optional[TaskStatus] = Query(default=None, alias="status"),
    priority: Optional[TaskPriority] = Query(default=None),
    category_id: Optional[uuid.UUID] = Query(default=None),
    assignee_id: Optional[uuid.UUID] = Query(default=None),
    due_before: Optional[datetime] = Query(default=None),
    due_after: Optional[datetime] = Query(default=None),
    sort_by: TaskSortField = Query(default=TaskSortField.CREATED_AT),
    order: SortOrder = Query(default=SortOrder.DESC),
    page: int = Query(default=1, ge=1),
    size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
    cache: CacheService = Depends(get_cache),
):
    """List tasks with search, filtering, sorting, and pagination.

    Regular users only see tasks they own; managers and admins see all tasks.
    """
    filters = TaskFilterParams(
        search=search,
        status=status_filter,
        priority=priority,
        category_id=category_id,
        assignee_id=assignee_id,
        due_before=due_before,
        due_after=due_after,
        sort_by=sort_by,
        order=order,
        page=page,
        size=size,
    )
    service = TaskService(db, cache=cache)
    items, total = await service.search(current_user, filters)
    return paginate(items, total=total, page=page, size=size, schema=TaskRead)


@router.post("", response_model=TaskRead, status_code=status.HTTP_201_CREATED)
async def create_task(
    data: TaskCreate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
    cache: CacheService = Depends(get_cache),
):
    service = TaskService(db, cache=cache)
    return await service.create(current_user, data)


@router.get("/{task_id}", response_model=TaskRead)
async def get_task(
    task_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    service = TaskService(db)
    task = await service.get_or_404(task_id)
    await service.assert_can_view(current_user, task)
    return task


@router.patch("/{task_id}", response_model=TaskRead)
async def update_task(
    task_id: uuid.UUID,
    data: TaskUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
    cache: CacheService = Depends(get_cache),
):
    service = TaskService(db, cache=cache)
    return await service.update(current_user, task_id, data)


@router.patch("/{task_id}/status", response_model=TaskRead)
async def update_task_status(
    task_id: uuid.UUID,
    data: TaskStatusUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
    cache: CacheService = Depends(get_cache),
):
    service = TaskService(db, cache=cache)
    return await service.update(current_user, task_id, TaskUpdate(status=data.status))


@router.delete("/{task_id}", response_model=Message)
async def delete_task(
    task_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
    cache: CacheService = Depends(get_cache),
):
    service = TaskService(db, cache=cache)
    await service.delete(current_user, task_id)
    return Message(message="Task deleted successfully")


@router.post("/{task_id}/attachment", response_model=TaskRead)
async def upload_task_attachment(
    task_id: uuid.UUID,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
    cache: CacheService = Depends(get_cache),
):
    """Upload a file attachment (max size and allowed types enforced server-side)."""
    service = TaskService(db, cache=cache)
    return await service.upload_attachment(current_user, task_id, file)
