from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_roles
from app.models import Order, OrderStatus, Restaurant, User, UserRole
from app.schemas.order import (
    CancelOrderRequest,
    CheckoutRequest,
    OrderRead,
    OrderStatusUpdate,
)
from app.services.orders import checkout_cart, transition_order

router = APIRouter(prefix="/orders", tags=["Orders"])


def accessible_order(db: Session, order_id: UUID, user: User) -> Order:
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if user.role == UserRole.ADMIN:
        return order
    if user.role == UserRole.CUSTOMER and order.customer_id == user.id:
        return order
    if user.role == UserRole.RESTAURANT_OWNER:
        restaurant = db.scalar(
            select(Restaurant).where(
                Restaurant.id == order.restaurant_id,
                Restaurant.owner_id == user.id,
            )
        )
        if restaurant:
            return order
    if user.role == UserRole.DELIVERY_PARTNER and order.delivery_assignment:
        if order.delivery_assignment.partner_id == user.id:
            return order
    raise HTTPException(status_code=403, detail="You cannot access this order")


@router.post("/checkout", response_model=OrderRead, status_code=201)
def checkout(
    payload: CheckoutRequest,
    customer: User = Depends(require_roles(UserRole.CUSTOMER)),
    db: Session = Depends(get_db),
) -> Order:
    return checkout_cart(
        db,
        customer=customer,
        delivery_address_id=payload.delivery_address_id,
        customer_note=payload.customer_note,
    )


@router.get("/mine", response_model=list[OrderRead])
def my_orders(
    status_filter: OrderStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    customer: User = Depends(require_roles(UserRole.CUSTOMER)),
    db: Session = Depends(get_db),
) -> list[Order]:
    stmt = select(Order).where(Order.customer_id == customer.id)
    if status_filter:
        stmt = stmt.where(Order.status == status_filter)
    stmt = stmt.order_by(Order.created_at.desc()).offset(offset).limit(limit)
    return list(db.scalars(stmt))


@router.get("/restaurant/{restaurant_id}", response_model=list[OrderRead])
def restaurant_orders(
    restaurant_id: UUID,
    status_filter: OrderStatus | None = Query(default=None, alias="status"),
    owner: User = Depends(require_roles(UserRole.RESTAURANT_OWNER, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> list[Order]:
    restaurant = db.get(Restaurant, restaurant_id)
    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    if owner.role != UserRole.ADMIN and restaurant.owner_id != owner.id:
        raise HTTPException(status_code=403, detail="Restaurant is not owned by you")
    stmt = select(Order).where(Order.restaurant_id == restaurant_id)
    if status_filter:
        stmt = stmt.where(Order.status == status_filter)
    return list(db.scalars(stmt.order_by(Order.created_at.desc())))


@router.get("/{order_id}", response_model=OrderRead)
def get_order(
    order_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Order:
    return accessible_order(db, order_id, current_user)


@router.post("/{order_id}/cancel", response_model=OrderRead)
def cancel_order(
    order_id: UUID,
    payload: CancelOrderRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Order:
    order = accessible_order(db, order_id, current_user)
    if current_user.role == UserRole.CUSTOMER and order.status != OrderStatus.PENDING:
        raise HTTPException(status_code=409, detail="Customers can cancel only pending orders")
    order.cancellation_reason = payload.reason
    return transition_order(
        db,
        order=order,
        new_status=OrderStatus.CANCELLED,
        actor_id=current_user.id,
        note=payload.reason,
    )


@router.patch("/{order_id}/status", response_model=OrderRead)
def update_order_status(
    order_id: UUID,
    payload: OrderStatusUpdate,
    actor: User = Depends(require_roles(UserRole.RESTAURANT_OWNER, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> Order:
    order = accessible_order(db, order_id, actor)
    restaurant_statuses = {
        OrderStatus.CONFIRMED,
        OrderStatus.PREPARING,
        OrderStatus.READY_FOR_PICKUP,
        OrderStatus.CANCELLED,
    }
    if actor.role != UserRole.ADMIN and payload.status not in restaurant_statuses:
        raise HTTPException(status_code=403, detail="Restaurant cannot set this order status")
    return transition_order(
        db,
        order=order,
        new_status=payload.status,
        actor_id=actor.id,
        note=payload.note,
    )
