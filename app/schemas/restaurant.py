from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import RestaurantStatus


class RestaurantCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    slug: str = Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$", max_length=180)
    description: str | None = None
    phone: str = Field(min_length=5, max_length=30)
    address: str = Field(min_length=5, max_length=255)
    city: str = Field(min_length=2, max_length=100)
    cuisine: str = Field(min_length=2, max_length=100)
    minimum_order: Decimal = Field(default=Decimal("0.00"), ge=0)
    delivery_fee: Decimal = Field(default=Decimal("0.00"), ge=0)


class RestaurantUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    description: str | None = None
    phone: str | None = Field(default=None, max_length=30)
    address: str | None = Field(default=None, max_length=255)
    city: str | None = Field(default=None, max_length=100)
    cuisine: str | None = Field(default=None, max_length=100)
    minimum_order: Decimal | None = Field(default=None, ge=0)
    delivery_fee: Decimal | None = Field(default=None, ge=0)
    is_open: bool | None = None


class RestaurantRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    owner_id: UUID
    name: str
    slug: str
    description: str | None
    phone: str
    address: str
    city: str
    cuisine: str
    status: RestaurantStatus
    is_open: bool
    minimum_order: Decimal
    delivery_fee: Decimal
    rating: Decimal
    created_at: datetime


class CategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    display_order: int = Field(default=0, ge=0)
    is_active: bool = True


class CategoryRead(CategoryCreate):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    restaurant_id: UUID


class MenuItemCreate(BaseModel):
    category_id: UUID | None = None
    name: str = Field(min_length=2, max_length=150)
    description: str | None = None
    price: Decimal = Field(gt=0)
    is_vegetarian: bool = False
    is_available: bool = True
    preparation_minutes: int = Field(default=20, ge=1, le=240)
    image_url: str | None = Field(default=None, max_length=500)


class MenuItemUpdate(BaseModel):
    category_id: UUID | None = None
    name: str | None = Field(default=None, min_length=2, max_length=150)
    description: str | None = None
    price: Decimal | None = Field(default=None, gt=0)
    is_vegetarian: bool | None = None
    is_available: bool | None = None
    preparation_minutes: int | None = Field(default=None, ge=1, le=240)
    image_url: str | None = Field(default=None, max_length=500)


class MenuItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    restaurant_id: UUID
    category_id: UUID | None
    name: str
    description: str | None
    price: Decimal
    is_vegetarian: bool
    is_available: bool
    preparation_minutes: int
    image_url: str | None
