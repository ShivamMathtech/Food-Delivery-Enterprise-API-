from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import require_roles
from app.models import Order, OrderStatus, Restaurant, User, UserRole

router = APIRouter(prefix="/analytics", tags=["Admin Analytics"])


@router.get("/overview")
def overview(
    _: User = Depends(require_roles(UserRole.ADMIN)), db: Session = Depends(get_db)
) -> dict:
    user_count = db.scalar(select(func.count(User.id))) or 0
    restaurant_count = db.scalar(select(func.count(Restaurant.id))) or 0
    order_count = db.scalar(select(func.count(Order.id))) or 0
    delivered_count = (
        db.scalar(select(func.count(Order.id)).where(Order.status == OrderStatus.DELIVERED)) or 0
    )
    revenue = (
        db.scalar(
            select(func.coalesce(func.sum(Order.grand_total), 0)).where(
                Order.status == OrderStatus.DELIVERED
            )
        )
        or Decimal("0.00")
    )
    return {
        "users": user_count,
        "restaurants": restaurant_count,
        "orders": order_count,
        "delivered_orders": delivered_count,
        "gross_delivered_value": str(revenue),
    }
