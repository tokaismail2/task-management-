"""Category service — CRUD with ownership-based access control."""
import uuid
from typing import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenException, NotFoundException
from app.models.category import Category
from app.models.user import User, UserRole
from app.repositories.category_repository import CategoryRepository
from app.schemas.category import CategoryCreate, CategoryUpdate


class CategoryService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.categories = CategoryRepository(session)

    def _assert_can_modify(self, user: User, category: Category) -> None:
        if user.role != UserRole.ADMIN and category.owner_id != user.id:
            raise ForbiddenException("You do not have permission to modify this category")

    async def get_or_404(self, category_id: uuid.UUID) -> Category:
        category = await self.categories.get(category_id)
        if not category:
            raise NotFoundException("Category not found")
        return category

    async def list_for_user(self, user: User, skip: int = 0, limit: int = 100) -> Sequence[Category]:
        if user.role == UserRole.ADMIN:
            return await self.categories.list_all(skip=skip, limit=limit)
        return await self.categories.list_by_owner(user.id, skip=skip, limit=limit)

    async def create(self, user: User, data: CategoryCreate) -> Category:
        category = await self.categories.create(**data.model_dump(), owner_id=user.id)
        await self.session.commit()
        return category

    async def update(self, user: User, category_id: uuid.UUID, data: CategoryUpdate) -> Category:
        category = await self.get_or_404(category_id)
        self._assert_can_modify(user, category)
        category = await self.categories.update(category, **data.model_dump(exclude_unset=True))
        await self.session.commit()
        return category

    async def delete(self, user: User, category_id: uuid.UUID) -> None:
        category = await self.get_or_404(category_id)
        self._assert_can_modify(user, category)
        await self.categories.delete(category)
        await self.session.commit()
