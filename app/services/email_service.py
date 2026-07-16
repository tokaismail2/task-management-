"""Email service — synchronous SMTP sender used inside Celery tasks."""
import smtplib
from email.message import EmailMessage

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class EmailService:
    """Kept synchronous on purpose: it runs inside Celery worker processes,
    not inside the async FastAPI event loop."""

    @staticmethod
    def send(to_email: str, subject: str, body: str) -> None:
        message = EmailMessage()
        message["From"] = settings.SMTP_FROM_EMAIL
        message["To"] = to_email
        message["Subject"] = subject
        message.set_content(body)

        try:
            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
                if settings.SMTP_TLS:
                    server.starttls()
                if settings.SMTP_USER:
                    server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                server.send_message(message)
            logger.info("email_sent", to=to_email, subject=subject)
        except Exception as exc:
            logger.error("email_send_failed", to=to_email, subject=subject, error=str(exc))
            raise
