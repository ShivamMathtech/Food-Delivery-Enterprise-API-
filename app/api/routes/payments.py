from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import require_roles
from app.models import Order, Payment, PaymentMethod, PaymentStatus, User, UserRole
from app.schemas.payment import MockPaymentWebhook, PaymentCreate, PaymentRead
from app.services.audit import write_audit

router = APIRouter(prefix="/payments", tags=["Payments"])


@router.post("/orders/{order_id}", response_model=PaymentRead, status_code=201)
def create_payment(
    order_id: UUID,
    payload: PaymentCreate,
    customer: User = Depends(require_roles(UserRole.CUSTOMER)),
    db: Session = Depends(get_db),
) -> Payment:
    existing = db.scalar(select(Payment).where(Payment.idempotency_key == payload.idempotency_key))
    if existing:
        if existing.order_id != order_id:
            raise HTTPException(status_code=409, detail="Idempotency key belongs to another order")
        return existing

    order = db.scalar(
        select(Order).where(Order.id == order_id, Order.customer_id == customer.id)
    )
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.status.value in {"cancelled", "delivered"}:
        raise HTTPException(status_code=409, detail="Payment cannot be created for this order")
    if order.payment_status == PaymentStatus.PAID:
        raise HTTPException(status_code=409, detail="Order is already paid")

    provider_reference = f"MOCK-{uuid4().hex[:20].upper()}"
    payment = Payment(
        order_id=order.id,
        method=payload.method,
        amount=order.grand_total,
        currency=order.currency,
        idempotency_key=payload.idempotency_key,
        provider_reference=provider_reference,
        status=PaymentStatus.PENDING,
        raw_response={"message": "Use mock webhook endpoint to simulate success or failure"},
    )
    if payload.method == PaymentMethod.COD:
        payment.provider = "cash_on_delivery"
    db.add(payment)
    db.flush()
    write_audit(
        db,
        actor_id=customer.id,
        action="payment.create",
        entity_type="payment",
        entity_id=payment.id,
        metadata={"order_id": str(order.id), "method": payload.method.value},
    )
    db.commit()
    db.refresh(payment)
    return payment


@router.post("/mock-webhook", response_model=PaymentRead)
def mock_webhook(
    payload: MockPaymentWebhook,
    _: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> Payment:
    payment = db.scalar(
        select(Payment).where(Payment.provider_reference == payload.provider_reference)
    )
    if not payment:
        raise HTTPException(status_code=404, detail="Payment reference not found")
    if payment.status in {PaymentStatus.PAID, PaymentStatus.FAILED}:
        return payment
    order = db.get(Order, payment.order_id)
    if payload.success:
        payment.status = PaymentStatus.PAID
        order.payment_status = PaymentStatus.PAID
        payment.raw_response = {"simulated": True, "success": True}
    else:
        payment.status = PaymentStatus.FAILED
        order.payment_status = PaymentStatus.FAILED
        payment.failure_reason = payload.failure_reason or "Mock gateway declined the payment"
        payment.raw_response = {"simulated": True, "success": False}
    db.commit()
    db.refresh(payment)
    return payment


@router.get("/orders/{order_id}", response_model=list[PaymentRead])
def order_payments(
    order_id: UUID,
    customer: User = Depends(require_roles(UserRole.CUSTOMER, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> list[Payment]:
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if customer.role != UserRole.ADMIN and order.customer_id != customer.id:
        raise HTTPException(status_code=403, detail="You cannot access these payments")
    return list(db.scalars(select(Payment).where(Payment.order_id == order_id)))
