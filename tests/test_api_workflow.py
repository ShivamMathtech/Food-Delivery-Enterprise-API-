from decimal import Decimal

from fastapi.testclient import TestClient

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models import (
    Address,
    MenuCategory,
    MenuItem,
    Restaurant,
    RestaurantStatus,
    User,
    UserRole,
)

PASSWORD = "Password@123"


def seed_workflow_data() -> dict[str, str]:
    with SessionLocal() as db:
        admin = User(
            email="admin@test.local",
            full_name="Admin",
            hashed_password=hash_password(PASSWORD),
            role=UserRole.ADMIN,
            is_verified=True,
        )
        owner = User(
            email="owner@test.local",
            full_name="Owner",
            hashed_password=hash_password(PASSWORD),
            role=UserRole.RESTAURANT_OWNER,
            is_verified=True,
        )
        customer = User(
            email="customer@test.local",
            full_name="Customer",
            hashed_password=hash_password(PASSWORD),
            role=UserRole.CUSTOMER,
            is_verified=True,
        )
        rider = User(
            email="rider@test.local",
            full_name="Rider",
            hashed_password=hash_password(PASSWORD),
            role=UserRole.DELIVERY_PARTNER,
            is_verified=True,
        )
        db.add_all([admin, owner, customer, rider])
        db.flush()
        address = Address(
            user_id=customer.id,
            label="Home",
            line1="10 Test Road",
            city="Dehradun",
            state="Uttarakhand",
            postal_code="248001",
            is_default=True,
        )
        restaurant = Restaurant(
            owner_id=owner.id,
            name="Test Kitchen",
            slug="test-kitchen",
            phone="9999999999",
            address="Test Market",
            city="Dehradun",
            cuisine="Indian",
            status=RestaurantStatus.APPROVED,
            is_open=True,
            minimum_order=Decimal("100.00"),
            delivery_fee=Decimal("30.00"),
        )
        db.add_all([address, restaurant])
        db.flush()
        category = MenuCategory(restaurant_id=restaurant.id, name="Meals")
        db.add(category)
        db.flush()
        item = MenuItem(
            restaurant_id=restaurant.id,
            category_id=category.id,
            name="Thali",
            price=Decimal("200.00"),
            is_vegetarian=True,
        )
        db.add(item)
        db.commit()
        return {
            "admin_email": admin.email,
            "owner_email": owner.email,
            "customer_email": customer.email,
            "rider_email": rider.email,
            "rider_id": str(rider.id),
            "address_id": str(address.id),
            "restaurant_id": str(restaurant.id),
            "item_id": str(item.id),
        }


def auth_header(client: TestClient, email: str) -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/login",
        data={"username": email, "password": PASSWORD},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_complete_order_lifecycle(client: TestClient):
    data = seed_workflow_data()
    customer_headers = auth_header(client, data["customer_email"])
    owner_headers = auth_header(client, data["owner_email"])
    admin_headers = auth_header(client, data["admin_email"])
    rider_headers = auth_header(client, data["rider_email"])

    cart = client.post(
        "/api/v1/cart/items",
        headers=customer_headers,
        json={"menu_item_id": data["item_id"], "quantity": 2},
    )
    assert cart.status_code == 201, cart.text
    assert cart.json()["subtotal"] == "400.00"

    checkout = client.post(
        "/api/v1/orders/checkout",
        headers=customer_headers,
        json={"delivery_address_id": data["address_id"]},
    )
    assert checkout.status_code == 201, checkout.text
    order = checkout.json()
    order_id = order["id"]
    assert order["grand_total"] == "450.00"

    payment = client.post(
        f"/api/v1/payments/orders/{order_id}",
        headers=customer_headers,
        json={"method": "mock_card", "idempotency_key": "test-payment-0001"},
    )
    assert payment.status_code == 201, payment.text
    provider_reference = payment.json()["provider_reference"]

    webhook = client.post(
        "/api/v1/payments/mock-webhook",
        headers=admin_headers,
        json={"provider_reference": provider_reference, "success": True},
    )
    assert webhook.status_code == 200, webhook.text
    assert webhook.json()["status"] == "paid"

    for new_status in ["confirmed", "preparing", "ready_for_pickup"]:
        response = client.patch(
            f"/api/v1/orders/{order_id}/status",
            headers=owner_headers,
            json={"status": new_status},
        )
        assert response.status_code == 200, response.text
        assert response.json()["status"] == new_status

    assignment = client.post(
        f"/api/v1/deliveries/orders/{order_id}/assign",
        headers=admin_headers,
        json={"partner_id": data["rider_id"]},
    )
    assert assignment.status_code == 201, assignment.text
    assignment_id = assignment.json()["id"]

    accepted = client.patch(
        f"/api/v1/deliveries/{assignment_id}/status",
        headers=rider_headers,
        json={"status": "accepted", "current_latitude": "30.3165", "current_longitude": "78.0322"},
    )
    assert accepted.status_code == 200, accepted.text

    picked_up = client.patch(
        f"/api/v1/deliveries/{assignment_id}/status",
        headers=rider_headers,
        json={"status": "picked_up"},
    )
    assert picked_up.status_code == 200, picked_up.text

    delivered = client.patch(
        f"/api/v1/deliveries/{assignment_id}/status",
        headers=rider_headers,
        json={"status": "delivered"},
    )
    assert delivered.status_code == 200, delivered.text

    final_order = client.get(f"/api/v1/orders/{order_id}", headers=customer_headers)
    assert final_order.status_code == 200, final_order.text
    assert final_order.json()["status"] == "delivered"
    assert final_order.json()["payment_status"] == "paid"
