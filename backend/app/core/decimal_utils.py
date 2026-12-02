from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from typing import Union

NumericInput = Union[Decimal, int, str]

MONEY_QUANT = Decimal("0.0001")
KHR_DISPLAY_QUANT = Decimal("0.01")
KHR_CASH_STEP = Decimal("100")
QTY_QUANT = Decimal("0.000001")
FX_QUANT = Decimal("0.00000001")
ZERO_MONEY = Decimal("0.0000")
ZERO_QTY = Decimal("0.000000")


def to_decimal(value: NumericInput) -> Decimal:
    """Convert int/str/Decimal to exact Decimal; floats are forbidden per CON-02."""
    if isinstance(value, float):
        raise TypeError("Floating-point values are prohibited for financial and stock calculations (CON-02).")
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value).strip())
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"Invalid decimal value: {value}") from exc


def round_money(value: NumericInput) -> Decimal:
    return to_decimal(value).quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)


def round_khr(value: NumericInput) -> Decimal:
    return to_decimal(value).quantize(KHR_DISPLAY_QUANT, rounding=ROUND_HALF_UP)


def round_khr_cash(value: NumericInput) -> Decimal:
    """Round KHR retail cash totals to nearest 100 KHR per BR-013."""
    d = to_decimal(value)
    return (d / KHR_CASH_STEP).quantize(Decimal("1"), rounding=ROUND_HALF_UP) * KHR_CASH_STEP


def round_qty(value: NumericInput) -> Decimal:
    return to_decimal(value).quantize(QTY_QUANT, rounding=ROUND_HALF_UP)


def round_fx(value: NumericInput) -> Decimal:
    return to_decimal(value).quantize(FX_QUANT, rounding=ROUND_HALF_UP)


def convert_to_base(amount: NumericInput, fx_rate_to_base: NumericInput) -> Decimal:
    """Convert transaction currency amount to company base currency with 4-decimal precision."""
    amt = to_decimal(amount)
    rate = to_decimal(fx_rate_to_base)
    if rate <= Decimal("0"):
        raise ValueError("Exchange rate must be strictly positive.")
    return round_money(amt * rate)
