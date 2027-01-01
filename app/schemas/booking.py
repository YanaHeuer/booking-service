import uuid

from pydantic import AwareDatetime, BaseModel, ConfigDict

from app.models.models import BookingStatus


class BookingCreate(BaseModel):
    resource_id: uuid.UUID
    # Timezone is mandatory: "10:00" without an offset is ambiguous.
    start_time: AwareDatetime
    end_time: AwareDatetime


class BookingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    resource_id: uuid.UUID
    user_id: uuid.UUID | None  # hidden for other people's bookings
    start_time: AwareDatetime
    end_time: AwareDatetime
    status: BookingStatus
    created_at: AwareDatetime
