import asyncio
import time
import uuid
from contextlib import asynccontextmanager

import redis.asyncio as redis
import structlog

from app.core.config import settings

logger = structlog.get_logger()

_redis_client: redis.Redis | None = None


def get_redis() -> redis.Redis:
    global _redis_client
    if _redis_client is None:
        _redis_client = redis.from_url(settings.REDIS_URL, decode_responses=True)
    return _redis_client


class LockAcquisitionError(Exception):
    """Raised when a distributed lock could not be acquired in time."""


@asynccontextmanager
async def resource_lock(
    resource_id: str,
    timeout: float = 5.0,
    ttl: int = 10,
    retry_delay: float = 0.1,
):
    """
    Distributed lock keyed by resource_id, so concurrent booking requests
    for the same resource are serialized instead of both passing the
    overlap check and writing conflicting rows.

    `timeout` is how long to wait for the lock to free up before giving up.
    """
    client = get_redis()
    lock_key = f"lock:resource:{resource_id}"
    token = str(uuid.uuid4())

    deadline = time.monotonic() + timeout
    acquired = await client.set(lock_key, token, nx=True, ex=ttl)
    while not acquired:
        if time.monotonic() >= deadline:
            logger.warning("lock_acquisition_failed", resource_id=resource_id)
            raise LockAcquisitionError(
                f"Resource {resource_id} is currently being booked by another request"
            )
        await asyncio.sleep(retry_delay)
        acquired = await client.set(lock_key, token, nx=True, ex=ttl)

    try:
        yield
    finally:
        # only release if we still own it
        current = await client.get(lock_key)
        if current == token:
            await client.delete(lock_key)
