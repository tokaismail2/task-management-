"""Pydantic schemas for the Task entity."""
import uuid
from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.task import TaskPriority, TaskStatus
from app.schemas.user import UserPublic


class TaskSortField(str, Enum):
    CREATED_AT = "created_at"
    DUE_DATE = "due_date"
    PRIORITY = "priority"
    TITLE = "title"


class SortOrder(str, Enum):
    ASC = "asc"
    DESC = "desc"


class TaskBase(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: Optional[str] = Field(default=None, max_length=5000)
    priority: TaskPriority = TaskPriority.MEDIUM
    due_date: Optional[datetime] = None
    category_id: Optional[uuid.UUID] = None
    assignee_id: Optional[uuid.UUID] = None


class TaskCreate(TaskBase):
    pass


class TaskUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=255)
    description: Optional[str] = Field(default=None, max_length=5000)
    priority: Optional[TaskPriority] = None
    status: Optional[TaskStatus] = None
    due_date: Optional[datetime] = None
    category_id: Optional[uuid.UUID] = None
    assignee_id: Optional[uuid.UUID] = None


class TaskStatusUpdate(BaseModel):
    status: TaskStatus


class TaskRead(TaskBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: TaskStatus
    attachment_path: Optional[str] = None
    owner: UserPublic
    assignee: Optional[UserPublic] = None
    created_at: datetime
    updated_at: datetime


class TaskFilterParams(BaseModel):
    """Query parameters accepted by GET /tasks for search/filter/sort/pagination."""

    search: Optional[str] = Field(default=None, description="Search in title/description")
    status: Optional[TaskStatus] = None
    priority: Optional[TaskPriority] = None
    category_id: Optional[uuid.UUID] = None
    assignee_id: Optional[uuid.UUID] = None
    due_before: Optional[datetime] = None
    due_after: Optional[datetime] = None
    sort_by: TaskSortField = TaskSortField.CREATED_AT
    order: SortOrder = SortOrder.DESC
    page: int = Field(default=1, ge=1)
    size: int = Field(default=20, ge=1, le=100)
