import uuid
import app.core.lock as lock_module

import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.core.security import hash_password
from app.db.session import Base
from app.models.models import Resource, User, UserRole

TEST_DATABASE_URL = "postgresql+asyncpg://booking:booking@localhost:5432/booking_test"


@pytest_asyncio.fixture
async def db_engine():
    engine = create_async_engine(TEST_DATABASE_URL)
    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS btree_gist"))
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()

@pytest_asyncio.fixture
async def session_factory(db_engine):
    """
    Returns a callable that opens a brand new AsyncSession on its own
    connection each time it's called. Tests that simulate two concurrent
    *requests* (e.g. the double-booking race test) should use this instead
    of sharing a single db_session, since AsyncSession isn't safe to use
    concurrently from more than one coroutine at a time - two real HTTP
    requests would each get their own session/connection anyway.
    """
    session_maker = sessionmaker(db_engine, class_=AsyncSession, expire_on_commit=False)

    def _make_session() -> AsyncSession:
        return session_maker()

    return _make_session


@pytest_asyncio.fixture
async def db_session(session_factory):
    async with session_factory() as session:
        yield session


@pytest_asyncio.fixture
async def test_user(db_session: AsyncSession) -> User:
    user = User(
        id=uuid.uuid4(),
        email="tester@example.com",
        hashed_password=hash_password("testpass123"),
        role=UserRole.USER,
    )
    db_session.add(user)
    await db_session.commit()
    return user


@pytest_asyncio.fixture
async def test_resource(db_session: AsyncSession) -> Resource:
    resource = Resource(id=uuid.uuid4(), name="Meeting Room A", capacity=4)
    db_session.add(resource)
    await db_session.commit()
    return resource


@pytest_asyncio.fixture(autouse=True)
async def _reset_redis_client():
    lock_module._redis_client = None
    yield
    if lock_module._redis_client is not None:
        await lock_module._redis_client.aclose()
        lock_module._redis_client = None