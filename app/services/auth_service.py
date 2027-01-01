import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

import structlog
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import ConflictError, InvalidCredentialsError, NotFoundError
from app.core.security import create_access_token, hash_password, verify_password
from app.models.models import RefreshToken, User, UserRole
from app.repositories.user_repository import UserRepository
from app.schemas.user import Token

logger = structlog.get_logger()

INVALID_REFRESH = "Invalid refresh token"


def _digest(token: str) -> str:
    # The token is 256 random bits, so a fast hash is enough.
    return hashlib.sha256(token.encode()).hexdigest()


class AuthService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = UserRepository(session)

    async def register(self, email: str, password: str, role: UserRole = UserRole.USER) -> User:
        user = User(email=email.lower(), hashed_password=await hash_password(password), role=role)
        self.repo.add(user)
        try:
            # The unique index decides, so concurrent sign-ups can't both win.
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            raise ConflictError("Email is already registered") from exc
        logger.info("user_registered", user_id=str(user.id))
        return user

    async def login(self, email: str, password: str) -> Token:
        user = await self.repo.get_by_email(email)
        # Give the connection back to the pool while bcrypt runs.
        await self.session.commit()
        valid = await verify_password(password, user.hashed_password if user else None)
        if not valid or not user.is_active:
            logger.warning("login_failed")
            raise InvalidCredentialsError("Incorrect email or password")
        tokens = self._issue(user.id, family_id=uuid.uuid4())
        await self.session.commit()
        logger.info("user_logged_in", user_id=str(user.id))
        return tokens

    async def refresh(self, token: str) -> Token:
        """Rotate: each refresh token works once. Reuse revokes the whole login."""
        row = await self._find(token)
        if row is None:
            raise InvalidCredentialsError(INVALID_REFRESH)
        if row.revoked_at is not None:
            await self._revoke(RefreshToken.family_id == row.family_id)
            await self.session.commit()
            logger.warning("refresh_token_reused", user_id=str(row.user_id))
            raise InvalidCredentialsError(INVALID_REFRESH)
        user = await self.session.get(User, row.user_id)
        if row.expires_at <= datetime.now(UTC) or user is None or not user.is_active:
            raise InvalidCredentialsError(INVALID_REFRESH)
        row.revoked_at = datetime.now(UTC)
        tokens = self._issue(row.user_id, row.family_id)
        await self.session.commit()
        return tokens

    async def logout(self, token: str) -> None:
        row = await self._find(token)
        if row is not None:
            await self._revoke(RefreshToken.family_id == row.family_id)
            await self.session.commit()

    async def set_active(self, email: str, active: bool) -> None:
        user = await self.repo.get_by_email(email)
        if user is None:
            raise NotFoundError("No such user")
        user.is_active = active
        if not active:
            await self._revoke(RefreshToken.user_id == user.id)
        await self.session.commit()
        logger.info("user_active_changed", user_id=str(user.id), active=active)

    async def _find(self, token: str) -> RefreshToken | None:
        stmt = select(RefreshToken).where(RefreshToken.token_hash == _digest(token))
        return await self.session.scalar(stmt.with_for_update())

    async def _revoke(self, condition) -> None:
        await self.session.execute(
            update(RefreshToken)
            .where(condition, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=datetime.now(UTC))
        )

    def _issue(self, user_id: uuid.UUID, family_id: uuid.UUID) -> Token:
        refresh = secrets.token_urlsafe(32)
        self.session.add(
            RefreshToken(
                user_id=user_id,
                family_id=family_id,
                token_hash=_digest(refresh),
                expires_at=datetime.now(UTC) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
            )
        )
        return Token(access_token=create_access_token(user_id), refresh_token=refresh)
