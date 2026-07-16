"""Import all models here so Alembic's autogenerate can discover them."""
from app.models.category import Category  # noqa: F401
from app.models.comment import Comment  # noqa: F401
from app.models.task import Task, TaskPriority, TaskStatus  # noqa: F401
from app.models.user import User, UserRole  # noqa: F401

__all__ = ["User", "UserRole", "Category", "Task", "TaskStatus", "TaskPriority", "Comment"]
