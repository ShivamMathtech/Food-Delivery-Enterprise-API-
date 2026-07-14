from fastapi import APIRouter

from app.api.routes import analytics, auth, cart, deliveries, orders, payments, restaurants, users

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(restaurants.router)
api_router.include_router(cart.router)
api_router.include_router(orders.router)
api_router.include_router(payments.router)
api_router.include_router(deliveries.router)
api_router.include_router(analytics.router)
