from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import require_roles
from app.models import Cart, CartItem, MenuItem, Restaurant, RestaurantStatus, User, UserRole
from app.schemas.cart import CartItemCreate, CartItemRead, CartItemUpdate, CartRead
from app.schemas.common import MessageResponse
from app.services.pricing import money

router = APIRouter(prefix="/cart", tags=["Cart"])


def get_or_create_cart(db: Session, user_id: UUID) -> Cart:
    cart = db.scalar(select(Cart).where(Cart.user_id == user_id))
    if not cart:
        cart = Cart(user_id=user_id)
        db.add(cart)
        db.commit()
        db.refresh(cart)
    return cart


def cart_response(cart: Cart) -> CartRead:
    items: list[CartItemRead] = []
    subtotal = Decimal("0.00")
    for cart_item in cart.items:
        item = cart_item.menu_item
        line_total = money(item.price * cart_item.quantity)
        subtotal += line_total
        items.append(
            CartItemRead(
                id=cart_item.id,
                menu_item_id=item.id,
                name=item.name,
                unit_price=item.price,
                quantity=cart_item.quantity,
                line_total=line_total,
                special_instructions=cart_item.special_instructions,
            )
        )
    return CartRead(
        id=cart.id,
        restaurant_id=cart.restaurant_id,
        items=items,
        subtotal=money(subtotal),
    )


@router.get("", response_model=CartRead)
def get_cart(
    customer: User = Depends(require_roles(UserRole.CUSTOMER)),
    db: Session = Depends(get_db),
) -> CartRead:
    return cart_response(get_or_create_cart(db, customer.id))


@router.post("/items", response_model=CartRead, status_code=201)
def add_item(
    payload: CartItemCreate,
    customer: User = Depends(require_roles(UserRole.CUSTOMER)),
    db: Session = Depends(get_db),
) -> CartRead:
    menu_item = db.get(MenuItem, payload.menu_item_id)
    if not menu_item or not menu_item.is_available:
        raise HTTPException(status_code=404, detail="Menu item is unavailable")
    restaurant = db.get(Restaurant, menu_item.restaurant_id)
    if not restaurant or restaurant.status != RestaurantStatus.APPROVED or not restaurant.is_open:
        raise HTTPException(status_code=409, detail="Restaurant is currently unavailable")

    cart = get_or_create_cart(db, customer.id)
    if cart.restaurant_id and cart.restaurant_id != restaurant.id:
        raise HTTPException(status_code=409, detail="A cart can contain items from only one restaurant")
    cart.restaurant_id = restaurant.id
    existing = db.scalar(
        select(CartItem).where(
            CartItem.cart_id == cart.id,
            CartItem.menu_item_id == menu_item.id,
        )
    )
    if existing:
        if existing.quantity + payload.quantity > 20:
            raise HTTPException(status_code=400, detail="Maximum quantity per item is 20")
        existing.quantity += payload.quantity
        existing.special_instructions = payload.special_instructions
    else:
        db.add(CartItem(cart_id=cart.id, **payload.model_dump()))
    db.commit()
    db.refresh(cart)
    return cart_response(cart)


@router.patch("/items/{cart_item_id}", response_model=CartRead)
def update_item(
    cart_item_id: UUID,
    payload: CartItemUpdate,
    customer: User = Depends(require_roles(UserRole.CUSTOMER)),
    db: Session = Depends(get_db),
) -> CartRead:
    cart = get_or_create_cart(db, customer.id)
    item = db.scalar(
        select(CartItem).where(CartItem.id == cart_item_id, CartItem.cart_id == cart.id)
    )
    if not item:
        raise HTTPException(status_code=404, detail="Cart item not found")
    item.quantity = payload.quantity
    item.special_instructions = payload.special_instructions
    db.commit()
    db.refresh(cart)
    return cart_response(cart)


@router.delete("/items/{cart_item_id}", response_model=CartRead)
def remove_item(
    cart_item_id: UUID,
    customer: User = Depends(require_roles(UserRole.CUSTOMER)),
    db: Session = Depends(get_db),
) -> CartRead:
    cart = get_or_create_cart(db, customer.id)
    item = db.scalar(
        select(CartItem).where(CartItem.id == cart_item_id, CartItem.cart_id == cart.id)
    )
    if not item:
        raise HTTPException(status_code=404, detail="Cart item not found")
    db.delete(item)
    db.flush()
    if not db.scalar(select(CartItem).where(CartItem.cart_id == cart.id).limit(1)):
        cart.restaurant_id = None
    db.commit()
    db.refresh(cart)
    return cart_response(cart)


@router.delete("", response_model=MessageResponse)
def clear_cart(
    customer: User = Depends(require_roles(UserRole.CUSTOMER)),
    db: Session = Depends(get_db),
) -> MessageResponse:
    cart = get_or_create_cart(db, customer.id)
    cart.items.clear()
    cart.restaurant_id = None
    db.commit()
    return MessageResponse(message="Cart cleared")
