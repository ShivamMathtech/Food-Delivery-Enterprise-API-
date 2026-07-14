from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import require_roles
from app.models import (
    DeliveryAssignment,
    DeliveryStatus,
    Order,
    OrderStatus,
    User,
    UserRole,
)
from app.schemas.delivery import DeliveryAssignRequest, DeliveryRead, DeliveryStatusUpdate
from app.services.orders import transition_order

router = APIRouter(prefix="/deliveries", tags=["Delivery Operations"])


@router.post("/orders/{order_id}/assign", response_model=DeliveryRead, status_code=201)
def assign_delivery_partner(
    order_id: UUID,
    payload: DeliveryAssignRequest,
    _: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> DeliveryAssignment:
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.status not in {OrderStatus.CONFIRMED, OrderStatus.PREPARING, OrderStatus.READY_FOR_PICKUP}:
        raise HTTPException(status_code=409, detail="Order is not ready for delivery assignment")
    partner = db.get(User, payload.partner_id)
    if not partner or partner.role != UserRole.DELIVERY_PARTNER or not partner.is_active:
        raise HTTPException(status_code=400, detail="Invalid delivery partner")
    existing = db.scalar(
        select(DeliveryAssignment).where(DeliveryAssignment.order_id == order_id)
    )
    if existing:
        raise HTTPException(status_code=409, detail="Order already has a delivery assignment")
    assignment = DeliveryAssignment(order_id=order_id, partner_id=partner.id)
    db.add(assignment)
    db.commit()
    db.refresh(assignment)
    return assignment


@router.get("/mine", response_model=list[DeliveryRead])
def my_assignments(
    partner: User = Depends(require_roles(UserRole.DELIVERY_PARTNER)),
    db: Session = Depends(get_db),
) -> list[DeliveryAssignment]:
    return list(
        db.scalars(
            select(DeliveryAssignment)
            .where(DeliveryAssignment.partner_id == partner.id)
            .order_by(DeliveryAssignment.created_at.desc())
        )
    )


@router.patch("/{assignment_id}/status", response_model=DeliveryRead)
def update_delivery_status(
    assignment_id: UUID,
    payload: DeliveryStatusUpdate,
    partner: User = Depends(require_roles(UserRole.DELIVERY_PARTNER)),
    db: Session = Depends(get_db),
) -> DeliveryAssignment:
    assignment = db.scalar(
        select(DeliveryAssignment).where(
            DeliveryAssignment.id == assignment_id,
            DeliveryAssignment.partner_id == partner.id,
        )
    )
    if not assignment:
        raise HTTPException(status_code=404, detail="Delivery assignment not found")

    allowed: dict[DeliveryStatus, set[DeliveryStatus]] = {
        DeliveryStatus.ASSIGNED: {DeliveryStatus.ACCEPTED, DeliveryStatus.REJECTED},
        DeliveryStatus.ACCEPTED: {DeliveryStatus.PICKED_UP},
        DeliveryStatus.PICKED_UP: {DeliveryStatus.DELIVERED},
        DeliveryStatus.DELIVERED: set(),
        DeliveryStatus.REJECTED: set(),
    }
    if payload.status not in allowed[assignment.status]:
        raise HTTPException(status_code=409, detail="Invalid delivery status transition")

    assignment.status = payload.status
    assignment.current_latitude = payload.current_latitude
    assignment.current_longitude = payload.current_longitude
    now = datetime.now(UTC)
    order = db.get(Order, assignment.order_id)
    if payload.status == DeliveryStatus.ACCEPTED:
        assignment.accepted_at = now
    elif payload.status == DeliveryStatus.PICKED_UP:
        assignment.picked_up_at = now
        transition_order(
            db,
            order=order,
            new_status=OrderStatus.PICKED_UP,
            actor_id=partner.id,
            note="Order collected by delivery partner",
        )
        transition_order(
            db,
            order=order,
            new_status=OrderStatus.OUT_FOR_DELIVERY,
            actor_id=partner.id,
            note="Delivery is in progress",
        )
    elif payload.status == DeliveryStatus.DELIVERED:
        assignment.delivered_at = now
        transition_order(
            db,
            order=order,
            new_status=OrderStatus.DELIVERED,
            actor_id=partner.id,
            note="Order delivered",
        )
    db.commit()
    db.refresh(assignment)
    return assignment
