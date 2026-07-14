from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import UserRole


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    phone: str | None
    full_name: str
    role: UserRole
    is_active: bool
    is_verified: bool
    created_at: datetime


class AddressCreate(BaseModel):
    label: str = Field(default="Home", max_length=50)
    line1: str = Field(min_length=3, max_length=255)
    line2: str | None = Field(default=None, max_length=255)
    city: str = Field(min_length=2, max_length=100)
    state: str = Field(min_length=2, max_length=100)
    postal_code: str = Field(min_length=3, max_length=20)
    latitude: str | None = None
    longitude: str | None = None
    is_default: bool = False


class AddressUpdate(BaseModel):
    label: str | None = Field(default=None, max_length=50)
    line1: str | None = Field(default=None, max_length=255)
    line2: str | None = Field(default=None, max_length=255)
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    postal_code: str | None = Field(default=None, max_length=20)
    latitude: str | None = None
    longitude: str | None = None
    is_default: bool | None = None


class AddressRead(AddressCreate):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_at: datetime
