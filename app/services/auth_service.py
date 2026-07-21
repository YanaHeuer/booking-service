import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password, verify_password
from app.models.models import User
from app.repositories.user_repository import UserRepository

logger = structlog.get_logger()


class EmailAlreadyRegisteredError(Exception):
    """Raised when trying to register an email that already exists."""


class InvalidCredentialsError(Exception):
    """Raised when login email/password don't match."""


class AuthService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = UserRepository(session)

    async def register(self, email: str, password: str) -> User:
        existing = await self.repo.get_by_email(email)
        if existing is not None:
            raise EmailAlreadyRegisteredError(f"Email {email} is already registered")

        user = await self.repo.create(email=email, hashed_password=hash_password(password))
        await self.session.commit()
        logger.info("user_registered", user_id=str(user.id))
        return user

    async def authenticate(self, email: str, password: str) -> str:
        """Validate credentials and return a signed JWT access token."""
        user = await self.repo.get_by_email(email)
        if user is None or not verify_password(password, user.hashed_password):
            raise InvalidCredentialsError("Incorrect email or password")

        token = create_access_token(subject=str(user.id))
        logger.info("user_logged_in", user_id=str(user.id))
        return token
