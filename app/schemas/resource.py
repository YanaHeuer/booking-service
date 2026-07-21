import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ResourceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=1000)
    capacity: int = Field(default=1, ge=1)


class ResourceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=1000)
    capacity: int | None = Field(default=None, ge=1)
    is_active: bool | None = None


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
