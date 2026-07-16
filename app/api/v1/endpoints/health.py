"""Health check endpoint — verifies DB and Redis connectivity."""
from fastapi import APIRouter, Depends
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.redis import get_redis
from app.db.session import get_db

router = APIRouter(tags=["Health"])


@router.get("/health")
async def health_check(db: AsyncSession = Depends(get_db), redis: Redis = Depends(get_redis)):
    status_report = {"status": "ok", "database": "ok", "redis": "ok"}

    try:
        await db.execute(text("SELECT 1"))
    except Exception as exc:
        status_report["database"] = f"error: {exc}"
        status_report["status"] = "degraded"

    try:
        await redis.ping()
    except Exception as exc:
        status_report["redis"] = f"error: {exc}"
        status_report["status"] = "degraded"

    return status_report
