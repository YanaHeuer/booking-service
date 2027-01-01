import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import CurrentUser, DbSession
from app.core.config import settings
from app.models.models import Booking, User, UserRole
from app.schemas.booking import BookingCreate, BookingRead
from app.services.booking_service import BookingService

router = APIRouter(prefix="/bookings", tags=["bookings"])


def _present(booking: Booking, viewer: User) -> BookingRead:
    read = BookingRead.model_validate(booking)
    if viewer.role is not UserRole.ADMIN and booking.user_id != viewer.id:
        read.user_id = None
    return read


@router.post("", response_model=BookingRead, status_code=status.HTTP_201_CREATED)
async def create_booking(payload: BookingCreate, db: DbSession, user: CurrentUser) -> BookingRead:
    booking = await BookingService(db).create(
        payload.resource_id, user.id, payload.start_time, payload.end_time
    )
    return _present(booking, user)


@router.get("/resource/{resource_id}", response_model=list[BookingRead])
async def list_bookings_for_resource(
    resource_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser,
    limit: Annotated[int, Query(ge=1, le=settings.MAX_PAGE_SIZE)] = settings.MAX_PAGE_SIZE,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[BookingRead]:
    bookings = await BookingService(db).list_for_resource(resource_id, limit, offset)
    return [_present(b, user) for b in bookings]


@router.delete("/{booking_id}", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_booking(booking_id: uuid.UUID, db: DbSession, user: CurrentUser) -> None:
    await BookingService(db).cancel(booking_id, user)
