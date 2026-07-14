from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import PaymentMethod, PaymentStatus


class PaymentCreate(BaseModel):
    method: PaymentMethod
    idempotency_key: str = Field(min_length=8, max_length=100)


class MockPaymentWebhook(BaseModel):
    provider_reference: str
    success: bool
    failure_reason: str | None = None


class PaymentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    order_id: UUID
    method: PaymentMethod
    status: PaymentStatus
    amount: Decimal
    currency: str
    provider: str
    provider_reference: str | None
    idempotency_key: str
    failure_reason: str | None
