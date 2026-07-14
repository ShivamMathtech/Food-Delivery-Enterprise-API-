from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.models.enums import DeliveryStatus


class DeliveryAssignRequest(BaseModel):
    partner_id: UUID


class DeliveryStatusUpdate(BaseModel):
    status: DeliveryStatus
    current_latitude: str | None = None
    current_longitude: str | None = None


class DeliveryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    order_id: UUID
    partner_id: UUID
    status: DeliveryStatus
    current_latitude: str | None
    current_longitude: str | None
