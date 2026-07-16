"""User service — profile management and admin user administration."""
import uuid
from typing import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenException, NotFoundException
from app.core.security import hash_password
from app.models.user import User, UserRole
from app.repositories.user_repository import UserRepository
from app.schemas.user import UserRoleUpdate, UserUpdate


class UserService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.users = UserRepository(session)

    async def get_by_id_or_404(self, user_id: uuid.UUID) -> User:
        user = await self.users.get(user_id)
        if not user:
            raise NotFoundException("User not found")
        return user

    async def list_users(self, skip: int = 0, limit: int = 100) -> Sequence[User]:
        return await self.users.list_all(skip=skip, limit=limit)

    async def update_profile(self, current_user: User, data: UserUpdate) -> User:
        update_fields = data.model_dump(exclude_unset=True, exclude_none=True)
        if "password" in update_fields:
            update_fields["hashed_password"] = hash_password(update_fields.pop("password"))
        # Regular users may not toggle their own is_active flag
        update_fields.pop("is_active", None)
        user = await self.users.update(current_user, **update_fields)
        await self.session.commit()
        return user

    async def update_role(self, actor: User, target_user_id: uuid.UUID, data: UserRoleUpdate) -> User:
        if actor.role != UserRole.ADMIN:
            raise ForbiddenException("Only admins may change user roles")
        target = await self.get_by_id_or_404(target_user_id)
        target = await self.users.update(target, role=data.role)
        await self.session.commit()
        return target

    async def deactivate(self, actor: User, target_user_id: uuid.UUID) -> User:
        if actor.role != UserRole.ADMIN:
            raise ForbiddenException("Only admins may deactivate users")
        target = await self.get_by_id_or_404(target_user_id)
        target = await self.users.update(target, is_active=False)
        await self.session.commit()
        return target
