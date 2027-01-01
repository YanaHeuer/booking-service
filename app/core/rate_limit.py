"""Fixed-window rate limiting in Postgres, so the limit holds across replicas."""

import hashlib
import time
from datetime import UTC, datetime

from sqlalchemy.dialects.postgresql import insert

from app.core.config import settings
from app.core.errors import TooManyRequestsError
from app.db.session import SessionFactory
from app.models.models import RateLimit


async def hit(scope: str, subject: str, limit: int, window_seconds: int) -> None:
    if not settings.RATE_LIMIT_ENABLED:
        return
    now = int(time.time())
    window = now - now % window_seconds
    stmt = (
        insert(RateLimit)
        .values(
            # Hashed: no emails or IPs at rest, and a fixed key length.
            key=hashlib.sha256(f"{scope}:{subject}".encode()).hexdigest(),
            window_start=datetime.fromtimestamp(window, UTC),
            hits=1,
        )
        .on_conflict_do_update(
            index_elements=["key", "window_start"], set_={"hits": RateLimit.hits + 1}
        )
        .returning(RateLimit.hits)
    )
    # Own transaction: the attempt counts even if the request then fails.
    async with SessionFactory.begin() as session:
        hits = await session.scalar(stmt)
    if hits > limit:
        raise TooManyRequestsError(retry_after=window + window_seconds - now)
