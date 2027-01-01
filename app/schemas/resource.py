import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ResourceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=1000)
    capacity: int = Field(default=1, ge=1)


class ResourceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=1000)
    capacity: int | None = Field(default=None, ge=1)
    is_active: bool | None = None

    @model_validator(mode="after")
    def reject_explicit_nulls(self) -> "ResourceUpdate":
        # Omitted means "keep". Explicit null only makes sense for description.
        for field in self.model_fields_set - {"description"}:
            if getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class ResourceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None
    capacity: int
    is_active: bool
    created_at: datetime


class Page(BaseModel):
    items: list[ResourceRead]
    total: int
    page: int
    page_size: int
