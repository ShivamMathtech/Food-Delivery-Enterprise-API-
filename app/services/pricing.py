from decimal import Decimal, ROUND_HALF_UP

MONEY = Decimal("0.01")


def money(value: Decimal | float | int | str) -> Decimal:
    return Decimal(str(value)).quantize(MONEY, rounding=ROUND_HALF_UP)


def calculate_totals(
    subtotal: Decimal,
    delivery_fee: Decimal,
    tax_rate: Decimal,
    discount: Decimal = Decimal("0.00"),
) -> dict[str, Decimal]:
    subtotal = money(subtotal)
    delivery_fee = money(delivery_fee)
    discount = min(money(discount), subtotal)
    taxable = subtotal - discount
    tax_amount = money(taxable * tax_rate)
    grand_total = money(taxable + tax_amount + delivery_fee)
    return {
        "subtotal": subtotal,
        "tax_amount": tax_amount,
        "delivery_fee": delivery_fee,
        "discount_amount": discount,
        "grand_total": grand_total,
    }
