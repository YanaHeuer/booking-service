from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import exc as sa_exc
from sqlalchemy import text

from app.api.v1 import auth, bookings, resources
from app.core.config import settings
from app.core.errors import DomainError, TooManyRequestsError
from app.core.observability import ObservabilityMiddleware, configure_logging
from app.db.session import engine

configure_logging(settings.LOG_LEVEL)
logger = structlog.get_logger()

# lock_not_available, query_canceled (statement_timeout)
OVERLOAD_SQLSTATES = {"55P03", "57014"}


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield
    await engine.dispose()


app = FastAPI(
    title=settings.APP_NAME,
    debug=settings.DEBUG,
    lifespan=lifespan,
    docs_url="/docs" if settings.ENABLE_DOCS else None,
    redoc_url=None,
    openapi_url="/openapi.json" if settings.ENABLE_DOCS else None,
)

for module in (auth, resources, bookings):
    app.include_router(module.router, prefix="/api/v1")

if settings.CORS_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )
app.add_middleware(ObservabilityMiddleware)  # added last = outermost


@app.exception_handler(DomainError)
async def domain_error_handler(_: Request, exc: DomainError) -> JSONResponse:
    headers = {}
    if exc.status_code == 401:
        headers["WWW-Authenticate"] = "Bearer"
    if isinstance(exc, TooManyRequestsError):
        headers["Retry-After"] = str(exc.retry_after)
    return JSONResponse({"detail": str(exc)}, status_code=exc.status_code, headers=headers)


def _unavailable() -> JSONResponse:
    return JSONResponse(
        {"detail": "Service temporarily unavailable"},
        status_code=503,
        headers={"Retry-After": "1"},
    )


@app.exception_handler(sa_exc.TimeoutError)  # connection pool exhausted
@app.exception_handler(OSError)  # database unreachable
async def unavailable_handler(_: Request, exc: Exception) -> JSONResponse:
    logger.error("database_unavailable", error=type(exc).__name__)
    return _unavailable()


@app.exception_handler(sa_exc.DBAPIError)
async def database_error_handler(_: Request, exc: sa_exc.DBAPIError) -> JSONResponse:
    sqlstate = getattr(exc.orig, "sqlstate", None)
    if sqlstate in OVERLOAD_SQLSTATES or exc.connection_invalidated:
        logger.error("database_unavailable", sqlstate=sqlstate)
        return _unavailable()
    raise exc


@app.get("/health", tags=["health"])
async def liveness() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/ready", tags=["health"])
async def readiness() -> Response:
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
    except Exception as exc:
        logger.error("readiness_failed", error=type(exc).__name__)
        return _unavailable()
    return JSONResponse({"status": "ready"})


@app.get("/metrics", include_in_schema=False)
async def metrics() -> Response:
    """Internal only: the reverse proxy blocks this path."""
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
