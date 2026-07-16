"""Pydantic schemas for the Comment entity."""
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.user import UserPublic


class CommentBase(BaseModel):
    content: str = Field(min_length=1, max_length=3000)


class CommentCreate(CommentBase):
    pass


class CommentUpdate(BaseModel):
    content: str = Field(min_length=1, max_length=3000)


class CommentRead(CommentBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    task_id: uuid.UUID
    author: UserPublic
    created_at: datetime
    updated_at: datetime
