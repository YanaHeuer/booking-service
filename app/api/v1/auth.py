from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm

from app.api.deps import DbSession
from app.core import rate_limit
from app.models.models import User
from app.schemas.user import RefreshRequest, Token, UserCreate, UserRead
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


def _ip(request: Request) -> str:
    # Behind the proxy uvicorn fills this from X-Forwarded-For (--proxy-headers).
    return request.client.host if request.client else "unknown"


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
async def register(payload: UserCreate, request: Request, db: DbSession) -> User:
    await rate_limit.hit("register:ip", _ip(request), limit=10, window_seconds=3600)
    return await AuthService(db).register(payload.email, payload.password)


@router.post("/login", response_model=Token)
async def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    request: Request,
    response: Response,
    db: DbSession,
) -> Token:
    """OAuth2 password flow; `username` is the user's email."""
    ip, email = _ip(request), form.username.lower()
    await rate_limit.hit("login:ip", ip, limit=30, window_seconds=300)
    await rate_limit.hit("login:ip-email", f"{ip}:{email}", limit=5, window_seconds=300)
    # Loose on purpose: a tight per-account limit would let anyone lock a user out.
    await rate_limit.hit("login:email", email, limit=100, window_seconds=3600)
    response.headers["Cache-Control"] = "no-store"
    return await AuthService(db).login(email, form.password)


@router.post("/refresh", response_model=Token)
async def refresh(
    payload: RefreshRequest, request: Request, response: Response, db: DbSession
) -> Token:
    await rate_limit.hit("refresh:ip", _ip(request), limit=60, window_seconds=300)
    response.headers["Cache-Control"] = "no-store"
    return await AuthService(db).refresh(payload.refresh_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(payload: RefreshRequest, db: DbSession) -> None:
    await AuthService(db).logout(payload.refresh_token)
