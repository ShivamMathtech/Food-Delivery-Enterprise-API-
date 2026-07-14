from decimal import Decimal

from sqlalchemy import select

from app.core.database import SessionLocal, engine
from app.core.security import hash_password
from app.models import (
    Address,
    Base,
    MenuCategory,
    MenuItem,
    Restaurant,
    RestaurantStatus,
    User,
    UserRole,
)


USERS = [
    ("admin@foodapp.local", "Platform Admin", UserRole.ADMIN),
    ("owner@foodapp.local", "Demo Restaurant Owner", UserRole.RESTAURANT_OWNER),
    ("customer@foodapp.local", "Demo Customer", UserRole.CUSTOMER),
    ("rider@foodapp.local", "Demo Delivery Partner", UserRole.DELIVERY_PARTNER),
]


def run() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        created: dict[UserRole, User] = {}
        for email, name, role in USERS:
            user = db.scalar(select(User).where(User.email == email))
            if not user:
                user = User(
                    email=email,
                    full_name=name,
                    hashed_password=hash_password("Password@123"),
                    role=role,
                    is_verified=True,
                )
                db.add(user)
                db.flush()
            created[role] = user

        customer = created[UserRole.CUSTOMER]
        if not db.scalar(select(Address).where(Address.user_id == customer.id)):
            db.add(
                Address(
                    user_id=customer.id,
                    label="Home",
                    line1="42 Demo Street",
                    city="Dehradun",
                    state="Uttarakhand",
                    postal_code="248001",
                    is_default=True,
                )
            )

        owner = created[UserRole.RESTAURANT_OWNER]
        restaurant = db.scalar(select(Restaurant).where(Restaurant.slug == "mountain-bites"))
        if not restaurant:
            restaurant = Restaurant(
                owner_id=owner.id,
                name="Mountain Bites",
                slug="mountain-bites",
                description="Seeded restaurant for local API exploration.",
                phone="9999999999",
                address="Rajpur Road",
                city="Dehradun",
                cuisine="North Indian",
                status=RestaurantStatus.APPROVED,
                is_open=True,
                minimum_order=Decimal("149.00"),
                delivery_fee=Decimal("39.00"),
            )
            db.add(restaurant)
            db.flush()
            category = MenuCategory(restaurant_id=restaurant.id, name="Main Course", display_order=1)
            db.add(category)
            db.flush()
            db.add_all(
                [
                    MenuItem(
                        restaurant_id=restaurant.id,
                        category_id=category.id,
                        name="Paneer Butter Masala",
                        description="Creamy tomato gravy with paneer.",
                        price=Decimal("249.00"),
                        is_vegetarian=True,
                    ),
                    MenuItem(
                        restaurant_id=restaurant.id,
                        category_id=category.id,
                        name="Veg Biryani",
                        description="Aromatic rice with vegetables.",
                        price=Decimal("199.00"),
                        is_vegetarian=True,
                    ),
                ]
            )
        db.commit()
    print("Seed complete. Demo password for all users: Password@123")


if __name__ == "__main__":
    run()
