from decimal import Decimal
from app.core.decimal_utils import round_khr, round_money, to_decimal


def compute_cambodia_payroll_line(
    *,
    basic_salary_usd: Decimal,
    allowances_usd: Decimal = Decimal("0"),
    overtime_usd: Decimal = Decimal("0"),
    bonuses_usd: Decimal = Decimal("0"),
    loan_deduction_usd: Decimal = Decimal("0"),
    fx_rate_usd_khr: Decimal = Decimal("4050"),
    is_resident: bool = True,
    tax_dependents: int = 0,
    nssf_wage_floor_khr: Decimal = Decimal("600000.00"),
    nssf_wage_ceiling_khr: Decimal = Decimal("1500000.00"),
    nssf_occ_risk_er_pct: Decimal = Decimal("0.800"),
    nssf_health_er_pct: Decimal = Decimal("2.600"),
    nssf_pension_er_pct: Decimal = Decimal("2.000"),
    nssf_pension_ee_pct: Decimal = Decimal("2.000"),
    tos_dependent_relief_khr: Decimal = Decimal("150000.00"),
    tos_non_resident_pct: Decimal = Decimal("20.000"),
    tos_brackets_khr: list[dict] | None = None,
) -> dict[str, Decimal]:
    """
    FR-134 / AC-006: Cambodia NSSF & Progressive Tax on Salary (ToS) calculation engine.
    All statutory parameters are injected from effective-dated PayStatutoryConfig rows.
    """
    gross_usd = round_money(
        to_decimal(basic_salary_usd)
        + to_decimal(allowances_usd)
        + to_decimal(overtime_usd)
        + to_decimal(bonuses_usd)
    )
    fx = to_decimal(fx_rate_usd_khr)
    gross_khr = round_khr(gross_usd * fx)

    # NSSF contributory wage clamped between floor (KHR 600,000) and ceiling (KHR 1,500,000)
    floor = to_decimal(nssf_wage_floor_khr)
    ceiling = to_decimal(nssf_wage_ceiling_khr)
    if gross_khr <= Decimal("0"):
        contributory_khr = Decimal("0.00")
    else:
        contributory_khr = min(max(gross_khr, floor), ceiling)

    nssf_ee_khr = round_khr(contributory_khr * (to_decimal(nssf_pension_ee_pct) / Decimal("100")))
    er_total_pct = (
        to_decimal(nssf_occ_risk_er_pct) + to_decimal(nssf_health_er_pct) + to_decimal(nssf_pension_er_pct)
    )
    nssf_er_khr = round_khr(contributory_khr * (er_total_pct / Decimal("100")))

    # Tax on Salary (ToS)
    if not is_resident:
        taxable_khr = gross_khr
        tos_khr = round_khr(taxable_khr * (to_decimal(tos_non_resident_pct) / Decimal("100")))
    else:
        relief_khr = Decimal(tax_dependents) * to_decimal(tos_dependent_relief_khr)
        taxable_khr = max(Decimal("0.00"), round_khr(gross_khr - nssf_ee_khr - relief_khr))
        brackets = tos_brackets_khr or [
            {"up_to": "1500000", "rate_pct": "0"},
            {"up_to": "2000000", "rate_pct": "5"},
            {"up_to": "8500000", "rate_pct": "10"},
            {"up_to": "12500000", "rate_pct": "15"},
            {"up_to": None, "rate_pct": "20"},
        ]
        tos_khr = Decimal("0.00")
        prev_limit = Decimal("0")
        for b in brackets:
            rate = to_decimal(b["rate_pct"]) / Decimal("100")
            upper = to_decimal(b["up_to"]) if b["up_to"] is not None else None
            if taxable_khr <= prev_limit:
                break
            band_amount = (min(taxable_khr, upper) - prev_limit) if upper is not None else (taxable_khr - prev_limit)
            if band_amount > Decimal("0"):
                tos_khr = round_khr(tos_khr + (band_amount * rate))
            if upper is not None:
                prev_limit = upper

    loan_khr = round_khr(to_decimal(loan_deduction_usd) * fx)
    net_pay_khr = max(Decimal("0.00"), round_khr(gross_khr - nssf_ee_khr - tos_khr - loan_khr))
    net_pay_base = round_money(net_pay_khr / fx)

    return {
        "gross_usd": gross_usd,
        "gross_khr": gross_khr,
        "nssf_contributory_khr": contributory_khr,
        "nssf_ee_khr": nssf_ee_khr,
        "nssf_er_khr": nssf_er_khr,
        "nssf_ee_base": round_money(nssf_ee_khr / fx),
        "nssf_er_base": round_money(nssf_er_khr / fx),
        "taxable_salary_khr": taxable_khr,
        "tos_khr": tos_khr,
        "tos_base": round_money(tos_khr / fx),
        "net_pay_khr": net_pay_khr,
        "net_pay_base": net_pay_base,
    }
