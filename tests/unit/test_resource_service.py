import pytest

from app.services.resource_service import ResourceNotFoundError, ResourceService


@pytest.mark.asyncio
async def test_create_and_get_resource(db_session):
    service = ResourceService(db_session)
    resource = await service.create_resource(name="Room A", description="Sunny room", capacity=4)

    fetched = await service.get_resource_or_raise(resource.id)
    assert fetched.name == "Room A"
    assert fetched.capacity == 4


@pytest.mark.asyncio
async def test_get_nonexistent_resource_raises(db_session):
    import uuid

    service = ResourceService(db_session)
    with pytest.raises(ResourceNotFoundError):
        await service.get_resource_or_raise(uuid.uuid4())


@pytest.mark.asyncio
async def test_pagination_respects_page_size(db_session):
    service = ResourceService(db_session)
    for i in range(5):
        await service.create_resource(name=f"Room {i}", description=None, capacity=1)

    items, total = await service.list_resources(page=1, page_size=2)
    assert total == 5
    assert len(items) == 2


@pytest.mark.asyncio
async def test_deactivate_resource_excludes_it_from_active_listing(db_session):
    service = ResourceService(db_session)
    resource = await service.create_resource(name="Room X", description=None, capacity=2)

    await service.deactivate_resource(resource.id)

    items, total = await service.list_resources(page=1, page_size=10)
    assert total == 0
    assert resource.id not in [r.id for r in items]
