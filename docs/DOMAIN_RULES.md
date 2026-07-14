# Core Domain Rules

## Cart

- One active cart per customer.
- A cart can contain items from only one restaurant.
- The restaurant must be approved and open.
- An unavailable menu item cannot be added or checked out.
- Maximum quantity for one cart line is 20.

## Checkout

- The address must belong to the customer.
- The minimum restaurant order is enforced.
- Item name and price are copied into order items so later menu edits do not alter historical orders.
- Tax, discount, delivery fee and total are stored independently.

## Order state machine

```text
PENDING -> CONFIRMED -> PREPARING -> READY_FOR_PICKUP
   |           |            |
   +-----------+------------+----> CANCELLED

READY_FOR_PICKUP -> PICKED_UP -> OUT_FOR_DELIVERY -> DELIVERED
```

Invalid state changes return HTTP 409.

## Payment

- Payment creation requires a unique idempotency key.
- Repeating the same request returns the existing payment.
- The included mock-card webhook is admin-protected for local demonstration.
- A real integration should verify provider signatures and never receive raw card credentials.

## Delivery

- Only active users with the delivery-partner role can be assigned.
- One active assignment is allowed per order.
- Delivery status has its own state machine and synchronizes the order lifecycle.
