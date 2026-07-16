"""Celery tasks that send transactional emails in the background."""
from app.core.logging import get_logger
from app.services.email_service import EmailService
from app.workers.celery_app import celery_app

logger = get_logger(__name__)


@celery_app.task(name="send_welcome_email", bind=True, max_retries=3, default_retry_delay=15)
def send_welcome_email(self, to_email: str, full_name: str) -> None:
    subject = "Welcome to Task Management API"
    body = (
        f"Hi {full_name},\n\n"
        "Your account has been created successfully. You can now sign in and "
        "start creating and managing tasks.\n\n"
        "— Task Management API"
    )
    try:
        EmailService.send(to_email, subject, body)
    except Exception as exc:
        logger.warning("send_welcome_email_retry", to=to_email, attempt=self.request.retries)
        raise self.retry(exc=exc)


@celery_app.task(name="send_task_assigned_email", bind=True, max_retries=3, default_retry_delay=15)
def send_task_assigned_email(self, assignee_user_id: str, task_title: str) -> None:
    """Looks up the assignee's email synchronously and sends a notification.

    Uses a plain (sync) DB connection since this executes in a Celery worker
    process outside of the FastAPI async event loop.
    """
    import asyncio

    from sqlalchemy import select

    from app.db.session import AsyncSessionLocal
    from app.models.user import User

    async def _lookup_email() -> str | None:
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(User).where(User.id == assignee_user_id))
            user = result.scalar_one_or_none()
            return user.email if user else None

    try:
        email = asyncio.run(_lookup_email())
        if not email:
            logger.warning("task_assigned_email_skipped_no_user", user_id=assignee_user_id)
            return
        subject = "You've been assigned a new task"
        body = f"You have been assigned to the task: '{task_title}'.\n\n— Task Management API"
        EmailService.send(email, subject, body)
    except Exception as exc:
        logger.warning("send_task_assigned_email_retry", user_id=assignee_user_id, attempt=self.request.retries)
        raise self.retry(exc=exc)
