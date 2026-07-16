"""Authentication service — registration, login, and token refresh."""
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AlreadyExistsException, UnauthorizedException
from app.core.security import (
    JWTError,
    TokenType,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.auth import TokenPair
from app.schemas.user import UserCreate
from app.workers.email_tasks import send_welcome_email


class AuthService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.users = UserRepository(session)

    async def register(self, data: UserCreate) -> User:
        if await self.users.email_exists(data.email):
            raise AlreadyExistsException("A user with this email already exists")

        user = await self.users.create(
            email=data.email,
            full_name=data.full_name,
            hashed_password=hash_password(data.password),
        )
        await self.session.commit()

        # Fire-and-forget async email job via Celery. Broker connectivity
        # issues must never fail the registration request itself.
        try:
            send_welcome_email.delay(user.email, user.full_name)
        except Exception as exc:  # pragma: no cover - resilience
            from app.core.logging import get_logger

            get_logger(__name__).warning("welcome_email_dispatch_failed", user_id=str(user.id), error=str(exc))

        return user

    async def authenticate(self, email: str, password: str) -> User:
        user = await self.users.get_by_email(email)
        if not user or not verify_password(password, user.hashed_password):
            raise UnauthorizedException("Incorrect email or password")
        if not user.is_active:
            raise UnauthorizedException("This account has been deactivated")
        return user

    async def login(self, email: str, password: str) -> TokenPair:
        user = await self.authenticate(email, password)
        return TokenPair(
            access_token=create_access_token(str(user.id), user.role.value),
            refresh_token=create_refresh_token(str(user.id)),
        )

    async def refresh_access_token(self, refresh_token: str) -> str:
        try:
            payload = decode_token(refresh_token)
        except JWTError:
            raise UnauthorizedException("Invalid or expired refresh token")

        if payload.get("type") != TokenType.REFRESH.value:
            raise UnauthorizedException("Invalid token type; expected a refresh token")

        user_id = payload.get("sub")
        try:
            user = await self.users.get(uuid.UUID(user_id)) if user_id else None
        except ValueError:
            raise UnauthorizedException("Invalid token subject")
        if not user or not user.is_active:
            raise UnauthorizedException("User not found or inactive")

        return create_access_token(str(user.id), user.role.value)
