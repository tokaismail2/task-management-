"""Category CRUD endpoints."""
import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.category import CategoryCreate, CategoryRead, CategoryUpdate
from app.schemas.common import Message, PaginatedResponse
from app.services.category_service import CategoryService
from app.utils.pagination import paginate

router = APIRouter(prefix="/categories", tags=["Categories"])


@router.get("", response_model=PaginatedResponse[CategoryRead])
async def list_categories(
    page: int = Query(default=1, ge=1),
    size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    service = CategoryService(db)
    items = await service.list_for_user(current_user, skip=(page - 1) * size, limit=size)
    total = await service.categories.count_by_owner(current_user.id)
    return paginate(items, total=total, page=page, size=size, schema=CategoryRead)


@router.post("", response_model=CategoryRead, status_code=status.HTTP_201_CREATED)
async def create_category(
    data: CategoryCreate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    service = CategoryService(db)
    return await service.create(current_user, data)


@router.get("/{category_id}", response_model=CategoryRead)
async def get_category(category_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    service = CategoryService(db)
    return await service.get_or_404(category_id)


@router.patch("/{category_id}", response_model=CategoryRead)
async def update_category(
    category_id: uuid.UUID,
    data: CategoryUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    service = CategoryService(db)
    return await service.update(current_user, category_id, data)


@router.delete("/{category_id}", response_model=Message)
async def delete_category(
    category_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    service = CategoryService(db)
    await service.delete(current_user, category_id)
    return Message(message="Category deleted successfully")
