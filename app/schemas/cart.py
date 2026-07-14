from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class CartItemCreate(BaseModel):
    menu_item_id: UUID
    quantity: int = Field(default=1, ge=1, le=20)
    special_instructions: str | None = Field(default=None, max_length=500)


class CartItemUpdate(BaseModel):
    quantity: int = Field(ge=1, le=20)
    special_instructions: str | None = Field(default=None, max_length=500)


class CartItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    menu_item_id: UUID
    name: str
    unit_price: Decimal
    quantity: int
    line_total: Decimal
    special_instructions: str | None


class CartRead(BaseModel):
    id: UUID
    restaurant_id: UUID | None
    items: list[CartItemRead]
    subtotal: Decimal
