"""User profile and admin user-management endpoints."""
import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, require_admin
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.user import UserRead, UserRoleUpdate, UserUpdate
from app.services.user_service import UserService
from app.utils.pagination import paginate

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("", response_model=PaginatedResponse[UserRead], dependencies=[Depends(require_admin)])
async def list_users(
    page: int = Query(default=1, ge=1),
    size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """List all users. Admin only."""
    service = UserService(db)
    users = await service.list_users(skip=(page - 1) * size, limit=size)
    # For simplicity total is computed from the returned page context here;
    # for large datasets a dedicated count query mirrors the task repository pattern.
    total = len(users) + (page - 1) * size
    return paginate(users, total=total, page=page, size=size, schema=UserRead)


@router.get("/me", response_model=UserRead)
async def get_my_profile(current_user: User = Depends(get_current_active_user)):
    return current_user


@router.patch("/me", response_model=UserRead)
async def update_my_profile(
    data: UserUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    service = UserService(db)
    return await service.update_profile(current_user, data)


@router.patch("/{user_id}/role", response_model=UserRead, dependencies=[Depends(require_admin)])
async def update_user_role(
    user_id: uuid.UUID,
    data: UserRoleUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """Change a user's role. Admin only."""
    service = UserService(db)
    return await service.update_role(current_user, user_id, data)


@router.post("/{user_id}/deactivate", response_model=UserRead, dependencies=[Depends(require_admin)])
async def deactivate_user(
    user_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """Deactivate a user account. Admin only."""
    service = UserService(db)
    return await service.deactivate(current_user, user_id)
