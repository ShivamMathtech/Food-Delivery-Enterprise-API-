from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_roles
from app.models import MenuCategory, MenuItem, Restaurant, RestaurantStatus, User, UserRole
from app.schemas.common import MessageResponse
from app.schemas.restaurant import (
    CategoryCreate,
    CategoryRead,
    MenuItemCreate,
    MenuItemRead,
    MenuItemUpdate,
    RestaurantCreate,
    RestaurantRead,
    RestaurantUpdate,
)
from app.services.audit import write_audit

router = APIRouter(prefix="/restaurants", tags=["Restaurants & Menus"])


def owned_restaurant(db: Session, restaurant_id: UUID, owner: User) -> Restaurant:
    restaurant = db.scalar(
        select(Restaurant).where(Restaurant.id == restaurant_id, Restaurant.owner_id == owner.id)
    )
    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found or not owned by you")
    return restaurant


@router.get("", response_model=list[RestaurantRead])
def list_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    search: str | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[Restaurant]:
    stmt = select(Restaurant).where(Restaurant.status == RestaurantStatus.APPROVED)
    if city:
        stmt = stmt.where(Restaurant.city.ilike(f"%{city}%"))
    if cuisine:
        stmt = stmt.where(Restaurant.cuisine.ilike(f"%{cuisine}%"))
    if search:
        stmt = stmt.where(
            or_(Restaurant.name.ilike(f"%{search}%"), Restaurant.cuisine.ilike(f"%{search}%"))
        )
    stmt = stmt.order_by(Restaurant.rating.desc(), Restaurant.name).offset(offset).limit(limit)
    return list(db.scalars(stmt))


@router.get("/mine", response_model=list[RestaurantRead])
def my_restaurants(
    owner: User = Depends(require_roles(UserRole.RESTAURANT_OWNER, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> list[Restaurant]:
    stmt = select(Restaurant).order_by(Restaurant.created_at.desc())
    if owner.role != UserRole.ADMIN:
        stmt = stmt.where(Restaurant.owner_id == owner.id)
    return list(db.scalars(stmt))


@router.post("", response_model=RestaurantRead, status_code=status.HTTP_201_CREATED)
def create_restaurant(
    payload: RestaurantCreate,
    owner: User = Depends(require_roles(UserRole.RESTAURANT_OWNER, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> Restaurant:
    if db.scalar(select(Restaurant).where(Restaurant.slug == payload.slug)):
        raise HTTPException(status_code=409, detail="Restaurant slug already exists")
    restaurant = Restaurant(owner_id=owner.id, **payload.model_dump())
    db.add(restaurant)
    db.flush()
    write_audit(
        db,
        actor_id=owner.id,
        action="restaurant.create",
        entity_type="restaurant",
        entity_id=restaurant.id,
    )
    db.commit()
    db.refresh(restaurant)
    return restaurant


@router.get("/{restaurant_id}", response_model=RestaurantRead)
def get_restaurant(restaurant_id: UUID, db: Session = Depends(get_db)) -> Restaurant:
    restaurant = db.get(Restaurant, restaurant_id)
    if not restaurant or restaurant.status != RestaurantStatus.APPROVED:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    return restaurant


@router.patch("/{restaurant_id}", response_model=RestaurantRead)
def update_restaurant(
    restaurant_id: UUID,
    payload: RestaurantUpdate,
    owner: User = Depends(require_roles(UserRole.RESTAURANT_OWNER, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> Restaurant:
    restaurant = db.get(Restaurant, restaurant_id) if owner.role == UserRole.ADMIN else owned_restaurant(db, restaurant_id, owner)
    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(restaurant, key, value)
    db.commit()
    db.refresh(restaurant)
    return restaurant


@router.post("/{restaurant_id}/approve", response_model=RestaurantRead)
def approve_restaurant(
    restaurant_id: UUID,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> Restaurant:
    restaurant = db.get(Restaurant, restaurant_id)
    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    restaurant.status = RestaurantStatus.APPROVED
    write_audit(
        db,
        actor_id=admin.id,
        action="restaurant.approve",
        entity_type="restaurant",
        entity_id=restaurant.id,
    )
    db.commit()
    db.refresh(restaurant)
    return restaurant


@router.get("/{restaurant_id}/menu", response_model=list[MenuItemRead])
def public_menu(restaurant_id: UUID, db: Session = Depends(get_db)) -> list[MenuItem]:
    restaurant = db.get(Restaurant, restaurant_id)
    if not restaurant or restaurant.status != RestaurantStatus.APPROVED:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    return list(
        db.scalars(
            select(MenuItem)
            .where(MenuItem.restaurant_id == restaurant_id, MenuItem.is_available.is_(True))
            .order_by(MenuItem.name)
        )
    )


@router.post("/{restaurant_id}/categories", response_model=CategoryRead, status_code=201)
def create_category(
    restaurant_id: UUID,
    payload: CategoryCreate,
    owner: User = Depends(require_roles(UserRole.RESTAURANT_OWNER, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> MenuCategory:
    if owner.role != UserRole.ADMIN:
        owned_restaurant(db, restaurant_id, owner)
    elif not db.get(Restaurant, restaurant_id):
        raise HTTPException(status_code=404, detail="Restaurant not found")
    category = MenuCategory(restaurant_id=restaurant_id, **payload.model_dump())
    db.add(category)
    db.commit()
    db.refresh(category)
    return category


@router.post("/{restaurant_id}/menu-items", response_model=MenuItemRead, status_code=201)
def create_menu_item(
    restaurant_id: UUID,
    payload: MenuItemCreate,
    owner: User = Depends(require_roles(UserRole.RESTAURANT_OWNER, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> MenuItem:
    if owner.role != UserRole.ADMIN:
        owned_restaurant(db, restaurant_id, owner)
    elif not db.get(Restaurant, restaurant_id):
        raise HTTPException(status_code=404, detail="Restaurant not found")
    if payload.category_id:
        category = db.scalar(
            select(MenuCategory).where(
                MenuCategory.id == payload.category_id,
                MenuCategory.restaurant_id == restaurant_id,
            )
        )
        if not category:
            raise HTTPException(status_code=400, detail="Category does not belong to this restaurant")
    item = MenuItem(restaurant_id=restaurant_id, **payload.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.patch("/{restaurant_id}/menu-items/{item_id}", response_model=MenuItemRead)
def update_menu_item(
    restaurant_id: UUID,
    item_id: UUID,
    payload: MenuItemUpdate,
    owner: User = Depends(require_roles(UserRole.RESTAURANT_OWNER, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> MenuItem:
    if owner.role != UserRole.ADMIN:
        owned_restaurant(db, restaurant_id, owner)
    item = db.scalar(
        select(MenuItem).where(MenuItem.id == item_id, MenuItem.restaurant_id == restaurant_id)
    )
    if not item:
        raise HTTPException(status_code=404, detail="Menu item not found")
    values = payload.model_dump(exclude_unset=True)
    if values.get("category_id"):
        category = db.scalar(
            select(MenuCategory).where(
                MenuCategory.id == values["category_id"],
                MenuCategory.restaurant_id == restaurant_id,
            )
        )
        if not category:
            raise HTTPException(status_code=400, detail="Invalid category")
    for key, value in values.items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return item


@router.delete("/{restaurant_id}/menu-items/{item_id}", response_model=MessageResponse)
def delete_menu_item(
    restaurant_id: UUID,
    item_id: UUID,
    owner: User = Depends(require_roles(UserRole.RESTAURANT_OWNER, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> MessageResponse:
    if owner.role != UserRole.ADMIN:
        owned_restaurant(db, restaurant_id, owner)
    item = db.scalar(
        select(MenuItem).where(MenuItem.id == item_id, MenuItem.restaurant_id == restaurant_id)
    )
    if not item:
        raise HTTPException(status_code=404, detail="Menu item not found")
    db.delete(item)
    db.commit()
    return MessageResponse(message="Menu item deleted")
