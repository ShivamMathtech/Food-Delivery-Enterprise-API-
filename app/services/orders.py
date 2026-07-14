from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import (
    Address,
    Cart,
    Order,
    OrderItem,
    OrderStatus,
    OrderStatusHistory,
    Restaurant,
    RestaurantStatus,
    User,
)
from app.services.audit import write_audit
from app.services.pricing import calculate_totals, money


def generate_order_number() -> str:
    return f"FD{datetime.now(UTC):%Y%m%d%H%M%S%f}"[-24:]


def checkout_cart(
    db: Session,
    *,
    customer: User,
    delivery_address_id: UUID,
    customer_note: str | None,
) -> Order:
    address = db.scalar(
        select(Address).where(Address.id == delivery_address_id, Address.user_id == customer.id)
    )
    if not address:
        raise HTTPException(status_code=404, detail="Delivery address not found")

    cart = db.scalar(select(Cart).where(Cart.user_id == customer.id))
    if not cart or not cart.items or not cart.restaurant_id:
        raise HTTPException(status_code=400, detail="Cart is empty")

    restaurant = db.get(Restaurant, cart.restaurant_id)
    if not restaurant or restaurant.status != RestaurantStatus.APPROVED or not restaurant.is_open:
        raise HTTPException(status_code=409, detail="Restaurant is currently unavailable")

    subtotal = Decimal("0.00")
    for cart_item in cart.items:
        menu_item = cart_item.menu_item
        if not menu_item.is_available:
            raise HTTPException(status_code=409, detail=f"{menu_item.name} is unavailable")
        subtotal += money(menu_item.price) * cart_item.quantity

    if subtotal < money(restaurant.minimum_order):
        raise HTTPException(
            status_code=400,
            detail=f"Minimum order amount is {restaurant.minimum_order}",
        )

    totals = calculate_totals(
        subtotal=subtotal,
        delivery_fee=restaurant.delivery_fee,
        tax_rate=Decimal(str(settings.tax_rate)),
    )
    max_preparation = max(item.menu_item.preparation_minutes for item in cart.items)
    order = Order(
        order_number=generate_order_number(),
        customer_id=customer.id,
        restaurant_id=restaurant.id,
        delivery_address_id=address.id,
        status=OrderStatus.PENDING,
        currency=settings.default_currency,
        customer_note=customer_note,
        estimated_delivery_at=datetime.now(UTC) + timedelta(minutes=max_preparation + 30),
        **totals,
    )
    db.add(order)
    db.flush()

    for cart_item in cart.items:
        item = cart_item.menu_item
        db.add(
            OrderItem(
                order_id=order.id,
                menu_item_id=item.id,
                item_name=item.name,
                unit_price=money(item.price),
                quantity=cart_item.quantity,
                line_total=money(item.price * cart_item.quantity),
                special_instructions=cart_item.special_instructions,
            )
        )

    db.add(
        OrderStatusHistory(
            order_id=order.id,
            status=OrderStatus.PENDING,
            changed_by_id=customer.id,
            note="Order created",
        )
    )
    write_audit(
        db,
        actor_id=customer.id,
        action="order.checkout",
        entity_type="order",
        entity_id=order.id,
        metadata={"order_number": order.order_number, "grand_total": str(order.grand_total)},
    )
    cart.items.clear()
    cart.restaurant_id = None
    db.commit()
    db.refresh(order)
    return order


ALLOWED_TRANSITIONS: dict[OrderStatus, set[OrderStatus]] = {
    OrderStatus.PENDING: {OrderStatus.CONFIRMED, OrderStatus.CANCELLED},
    OrderStatus.CONFIRMED: {OrderStatus.PREPARING, OrderStatus.CANCELLED},
    OrderStatus.PREPARING: {OrderStatus.READY_FOR_PICKUP, OrderStatus.CANCELLED},
    OrderStatus.READY_FOR_PICKUP: {OrderStatus.PICKED_UP},
    OrderStatus.PICKED_UP: {OrderStatus.OUT_FOR_DELIVERY},
    OrderStatus.OUT_FOR_DELIVERY: {OrderStatus.DELIVERED},
    OrderStatus.DELIVERED: set(),
    OrderStatus.CANCELLED: set(),
}


def transition_order(
    db: Session,
    *,
    order: Order,
    new_status: OrderStatus,
    actor_id: UUID,
    note: str | None = None,
) -> Order:
    if new_status not in ALLOWED_TRANSITIONS[order.status]:
        raise HTTPException(
            status_code=409,
            detail=f"Invalid status transition: {order.status} -> {new_status}",
        )
    order.status = new_status
    if new_status == OrderStatus.DELIVERED:
        order.delivered_at = datetime.now(UTC)
    db.add(
        OrderStatusHistory(
            order_id=order.id,
            status=new_status,
            changed_by_id=actor_id,
            note=note,
        )
    )
    write_audit(
        db,
        actor_id=actor_id,
        action="order.status_changed",
        entity_type="order",
        entity_id=order.id,
        metadata={"new_status": new_status.value},
    )
    db.commit()
    db.refresh(order)
    return order
