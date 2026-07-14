from decimal import Decimal

from app.services.pricing import calculate_totals


def test_calculate_totals_with_tax_delivery_and_discount():
    result = calculate_totals(
        subtotal=Decimal("500"),
        delivery_fee=Decimal("40"),
        tax_rate=Decimal("0.05"),
        discount=Decimal("100"),
    )
    assert result["subtotal"] == Decimal("500.00")
    assert result["discount_amount"] == Decimal("100.00")
    assert result["tax_amount"] == Decimal("20.00")
    assert result["grand_total"] == Decimal("460.00")
