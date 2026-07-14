from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import OrderStatus, PaymentStatus


class CheckoutRequest(BaseModel):
    delivery_address_id: UUID
    customer_note: str | None = Field(default=None, max_length=500)


class CancelOrderRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=255)


class OrderStatusUpdate(BaseModel):
    status: OrderStatus
    note: str | None = Field(default=None, max_length=255)


class OrderItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    menu_item_id: UUID | None
    item_name: str
    unit_price: Decimal
    quantity: int
    line_total: Decimal
    special_instructions: str | None


class OrderHistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    status: OrderStatus
    note: str | None
    created_at: datetime


class OrderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    order_number: str
    customer_id: UUID
    restaurant_id: UUID
    delivery_address_id: UUID
    status: OrderStatus
    payment_status: PaymentStatus
    subtotal: Decimal
    tax_amount: Decimal
    delivery_fee: Decimal
    discount_amount: Decimal
    grand_total: Decimal
    currency: str
    customer_note: str | None
    estimated_delivery_at: datetime | None
    delivered_at: datetime | None
    cancellation_reason: str | None
    created_at: datetime
    items: list[OrderItemRead]
    histories: list[OrderHistoryRead]
