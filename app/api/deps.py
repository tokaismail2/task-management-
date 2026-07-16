"""Shared FastAPI dependencies: DB sessions, current user resolution, RBAC."""
import uuid
from typing import Callable

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenException, UnauthorizedException
from app.core.redis import CacheService, get_redis
from app.core.security import JWTError, TokenType, decode_token
from app.db.session import get_db
from app.models.user import User, UserRole
from app.repositories.user_repository import UserRepository

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)


async def get_current_user(
    token: str | None = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    if not token:
        raise UnauthorizedException("Not authenticated")

    try:
        payload = decode_token(token)
    except JWTError:
        raise UnauthorizedException("Invalid or expired token")

    if payload.get("type") != TokenType.ACCESS.value:
        raise UnauthorizedException("Invalid token type; expected an access token")

    user_id = payload.get("sub")
    try:
        parsed_id = uuid.UUID(user_id)
    except (TypeError, ValueError):
        raise UnauthorizedException("Invalid token subject")

    users = UserRepository(db)
    user = await users.get(parsed_id)
    if not user:
        raise UnauthorizedException("User not found")
    if not user.is_active:
        raise UnauthorizedException("This account has been deactivated")
    return user


async def get_current_active_user(user: User = Depends(get_current_user)) -> User:
    return user


def require_roles(*allowed_roles: UserRole) -> Callable:
    """Dependency factory enforcing that the current user has one of the given roles."""

    async def _checker(user: User = Depends(get_current_active_user)) -> User:
     print("EMAIL:", user.email)
     print("ID:", user.id)
     print("ROLE:", user.role)

     if user.role not in allowed_roles:
        raise ForbiddenException(
            f"This action requires one of the following roles: {', '.join(r.value for r in allowed_roles)}"
        )
     return user

    return _checker


require_admin = require_roles(UserRole.ADMIN)
require_manager_or_admin = require_roles(UserRole.ADMIN, UserRole.MANAGER)


async def get_cache(redis: Redis = Depends(get_redis)) -> CacheService:
    return CacheService(redis)
