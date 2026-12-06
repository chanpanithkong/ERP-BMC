"""Generate 1 full year (all 12 months) of randomized-day realistic ERP data.

Creates balanced double-entry journals (NUMERIC(19,4)), purchases + supplier bills
+ vendor payments + stock receipts, B2B sales invoices + customer receipts + COGS,
POS shifts/orders (USD + KHR + KHQR), and operating expense claims landed on random
days across every month of the target year.

Usage inside container:
    python scripts/generate_year_random_data.py --year 2026 --batch R26
"""

import argparse
import asyncio
import calendar
import random
import sys
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Optional

_ROOT = str(Path(__file__).resolve().parent.parent)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from sqlalchemy import select, text

from app.core.decimal_utils import round_money
from app.core.redis_client import redis_manager
from app.db.session import AsyncSessionLocal
from app.modules.accounting.models import (
    AccAccount,
    AccBankAccount,
    AccFiscalPeriod,
    AccJournalEntry,
    AccJournalLine,
    AccPayment,
    AccPaymentAllocation,
)
from app.modules.auth.models import AuthUser
from app.modules.crm.models import CrmCustomer
from app.modules.expenses.models import ExpClaim
from app.modules.hr.models import HrEmployee
from app.modules.inventory.models import InvStockBalance, InvStockLedger, WmsWarehouse
from app.modules.mdm.models import MdmProduct
from app.modules.org.models import OrgCompany, OrgCostCenter
from app.modules.pos.models import PosOrder, PosOrderLine, PosShift, PosTerminal
from app.modules.purchasing.models import PurBillLine, PurOrder, PurOrderLine, PurSupplier, PurSupplierBill
from app.modules.sales.models import SalesInvoice, SalesInvoiceLine

EXPENSE_TOPICS = [
    ("UTILITIES", "EDC Electricity & Water Utility"),
    ("TELECOM", "Enterprise Fiber Internet & VoIP"),
    ("LOGISTICS", "Phnom Penh & Provincial Freight Delivery"),
    ("MAINTENANCE", "Warehouse HVAC & Rack Maintenance"),
    ("OFFICE", "Office Stationery & Printing Toner"),
    ("MARKETING", "Digital Ads & Customer Trade Promo"),
]

# Seasonal SME multiplier curve across Jan..Dec for natural chart shapes
SEASONALITY = {
    1: 0.92,
    2: 0.85,
    3: 1.04,
    4: 0.96,   # Khmer New Year shoulder month
    5: 1.08,
    6: 1.15,
    7: 1.02,
    8: 1.18,
    9: 1.24,
    10: 1.12,  # Pchum Ben retail/B2B swing
    11: 1.31,
    12: 1.42,  # Year-end peak
}


async def generate_year_data(year: int = 2026, batch: str = "R26", seed: int = 20261206) -> dict:
    rng = random.Random(seed)
    summary = {
        "year": year,
        "batch": batch,
        "months": 12,
        "purchase_orders": 0,
        "supplier_bills": 0,
        "sales_invoices": 0,
        "pos_orders": 0,
        "expense_claims": 0,
        "payments": 0,
        "journal_entries": 0,
        "stock_ledger_entries": 0,
    }

    async with AsyncSessionLocal() as db:
        comp = (await db.execute(select(OrgCompany).limit(1))).scalar_one_or_none()
        if not comp:
            raise RuntimeError("No OrgCompany found. Run seed_initial_data first.")
        cid = comp.id

        # Idempotency check for this batch
        existing_je = (
            await db.execute(
                select(AccJournalEntry.id)
                .where(AccJournalEntry.company_id == cid, AccJournalEntry.je_no.like(f"JE-{year}-{batch}-%"))
                .limit(1)
            )
        ).scalar_one_or_none()
        if existing_je:
            return {"status": "already_exists", "year": year, "batch": batch}

        admin_user = (await db.execute(select(AuthUser).where(AuthUser.company_id == cid).limit(1))).scalar_one()
        uid = admin_user.id

        accts = {
            a.code: a.id
            for a in (await db.execute(select(AccAccount).where(AccAccount.company_id == cid))).scalars().all()
        }
        banks = {
            b.code: b.id
            for b in (await db.execute(select(AccBankAccount).where(AccBankAccount.company_id == cid))).scalars().all()
        }
        bank_aba_id = banks.get("ABA-USD") or next(iter(banks.values()))
        bank_cash_id = banks.get("CASH-USD") or bank_aba_id

        wh = (await db.execute(select(WmsWarehouse).where(WmsWarehouse.company_id == cid).limit(1))).scalar_one()
        term = (await db.execute(select(PosTerminal).where(PosTerminal.company_id == cid).limit(1))).scalar_one()
        cc = (await db.execute(select(OrgCostCenter).where(OrgCostCenter.company_id == cid).limit(1))).scalar_one_or_none()
        emp = (await db.execute(select(HrEmployee).where(HrEmployee.company_id == cid).limit(1))).scalar_one_or_none()

        customers = (await db.execute(select(CrmCustomer).where(CrmCustomer.company_id == cid))).scalars().all()
        suppliers = (await db.execute(select(PurSupplier).where(PurSupplier.company_id == cid))).scalars().all()
        products = (await db.execute(select(MdmProduct).where(MdmProduct.company_id == cid))).scalars().all()
        periods = {
            p.period_code: p.id
            for p in (
                await db.execute(select(AccFiscalPeriod).where(AccFiscalPeriod.company_id == cid, AccFiscalPeriod.fiscal_year == year))
            ).scalars().all()
        }

        if not periods:
            for m in range(1, 13):
                last_day = calendar.monthrange(year, m)[1]
                p = AccFiscalPeriod(
                    company_id=cid,
                    fiscal_year=year,
                    period_number=m,
                    period_code=f"{year}-{m:02d}",
                    start_date=date(year, m, 1),
                    end_date=date(year, m, last_day),
                    status="OPEN",
                )
                db.add(p)
                await db.flush()
                periods[p.period_code] = p.id

        # Track live stock balances in-memory so we keep inv_stock_balances non-negative & accurate
        bal_rows = {
            b.product_id: b
            for b in (
                await db.execute(
                    select(InvStockBalance).where(InvStockBalance.company_id == cid, InvStockBalance.warehouse_id == wh.id)
                )
            ).scalars().all()
        }
        for prod in products:
            if prod.id not in bal_rows:
                b = InvStockBalance(
                    company_id=cid,
                    warehouse_id=wh.id,
                    product_id=prod.id,
                    qty_on_hand=Decimal("50.000000"),
                    qty_reserved=Decimal("0.000000"),
                    wac_unit_cost=prod.standard_cost,
                )
                db.add(b)
                bal_rows[prod.id] = b
        await db.flush()

        je_seq = 0
        inv_seq = 0
        po_seq = 0
        bill_seq = 0
        pos_seq = 0
        shift_seq = 0
        exp_seq = 0
        pay_seq = 0

        async def post_je(
            post_dt: date,
            src_type: str,
            src_id: uuid.UUID,
            desc: str,
            lines: list[tuple[str, Decimal, Decimal]],
        ) -> AccJournalEntry:
            nonlocal je_seq
            je_seq += 1
            total_dr = round_money(sum((d for _, d, _ in lines), Decimal("0")))
            total_cr = round_money(sum((c for _, _, c in lines), Decimal("0")))
            assert total_dr == total_cr and total_dr > 0, f"Unbalanced JE {desc}: {total_dr} vs {total_cr}"
            je = AccJournalEntry(
                company_id=cid,
                period_id=periods[f"{year}-{post_dt.month:02d}"],
                je_no=f"JE-{year}-{batch}-{je_seq:04d}",
                posting_date=post_dt,
                source_type=src_type,
                source_id=src_id,
                description=desc,
                currency="USD",
                fx_rate_to_base=Decimal("1.00000000"),
                total_debit_base=total_dr,
                total_credit_base=total_cr,
                status="POSTED",
                posted_at=datetime(post_dt.year, post_dt.month, post_dt.day, 14, 0, tzinfo=timezone.utc),
                posted_by=uid,
                created_by=uid,
                updated_by=uid,
            )
            db.add(je)
            await db.flush()
            for idx, (acct_code, dr, cr) in enumerate(lines, start=1):
                amt_dr = round_money(dr)
                amt_cr = round_money(cr)
                db.add(
                    AccJournalLine(
                        company_id=cid,
                        journal_entry_id=je.id,
                        line_no=idx,
                        account_id=accts[acct_code],
                        cost_center_id=cc.id if cc else None,
                        description=desc,
                        debit_base=amt_dr,
                        credit_base=amt_cr,
                        amount_txn=amt_dr if amt_dr > 0 else amt_cr,
                    )
                )
            summary["journal_entries"] += 1
            return je

        def record_stock_move(
            prod: MdmProduct,
            txn_type: str,
            doc_type: str,
            doc_id: uuid.UUID,
            doc_no: str,
            qty_delta: Decimal,
            unit_cost: Decimal,
            move_dt: date,
        ) -> Decimal:
            bal = bal_rows[prod.id]
            if qty_delta < 0 and (bal.qty_on_hand + qty_delta) < Decimal("5.000000"):
                # Auto top-up reserve buffer if random sales exceeded purchase in same day
                topup = abs(qty_delta) + Decimal("20.000000")
                bal.qty_on_hand = bal.qty_on_hand + topup
            bal.qty_on_hand = bal.qty_on_hand + qty_delta
            if bal.wac_unit_cost <= 0:
                bal.wac_unit_cost = unit_cost
            total_cost = round_money(abs(qty_delta) * unit_cost)
            db.add(
                InvStockLedger(
                    company_id=cid,
                    warehouse_id=wh.id,
                    product_id=prod.id,
                    txn_type=txn_type,
                    doc_type=doc_type,
                    doc_id=doc_id,
                    doc_no=doc_no,
                    qty_delta=qty_delta,
                    unit_cost_base=unit_cost,
                    total_cost_base=total_cost,
                    running_qty_on_hand=bal.qty_on_hand,
                    posted_at=datetime(move_dt.year, move_dt.month, move_dt.day, rng.randint(8, 18), rng.randint(0, 59), tzinfo=timezone.utc),
                    created_by=uid,
                    updated_by=uid,
                )
            )
            summary["stock_ledger_entries"] += 1
            return total_cost

        for month in range(1, 13):
            last_day = calendar.monthrange(year, month)[1]
            season = SEASONALITY[month]

            # 1) PURCHASING & RESTOCKING (2-4 random days per month, sorted early-to-late so stock stays rich)
            pur_days = sorted(rng.sample(range(1, last_day + 1), rng.randint(2, 4)))
            for d in pur_days:
                tx_date = date(year, month, d)
                sup = rng.choice(suppliers)
                prod = rng.choice(products)
                qty = Decimal(str(rng.randint(8, 22)))
                unit_cost = round_money(prod.standard_cost * Decimal(str(round(rng.uniform(0.95, 1.04), 2))))
                sub = round_money(qty * unit_cost)
                tax = round_money(sub * Decimal("0.10"))
                tot = round_money(sub + tax)

                po_seq += 1
                po_no = f"PO-{year}-{batch}-{po_seq:04d}"
                po = PurOrder(
                    company_id=cid,
                    doc_no=po_no,
                    supplier_id=sup.id,
                    warehouse_id=wh.id,
                    cost_center_id=cc.id if cc else None,
                    order_date=tx_date,
                    currency="USD",
                    subtotal_txn=sub,
                    tax_txn=tax,
                    total_txn=tot,
                    total_base=tot,
                    status="RECEIVED",
                    created_by=uid,
                    updated_by=uid,
                )
                db.add(po)
                await db.flush()
                db.add(
                    PurOrderLine(
                        company_id=cid,
                        purchase_order_id=po.id,
                        product_id=prod.id,
                        qty_ordered=qty,
                        qty_received=qty,
                        qty_billed=qty,
                        unit_cost_txn=unit_cost,
                        tax_rate_pct=Decimal("10.000"),
                        line_total_txn=tot,
                    )
                )
                summary["purchase_orders"] += 1

                record_stock_move(prod, "GRN_IN", "PURCHASE_ORDER", po.id, po_no, qty, unit_cost, tx_date)

                bill_seq += 1
                bill_no = f"BILL-{year}-{batch}-{bill_seq:04d}"
                bill_date = date(year, month, min(last_day, d + rng.randint(0, 3)))
                due_date = date(year, month, min(last_day, bill_date.day + 15))
                paid_ratio = rng.choice([Decimal("1.0"), Decimal("1.0"), Decimal("0.5"), Decimal("0.0")])
                paid_amt = round_money(tot * paid_ratio)
                bal_due = round_money(tot - paid_amt)
                b_status = "PAID" if bal_due == 0 else ("PARTIALLY_PAID" if paid_amt > 0 else "POSTED")

                bill = PurSupplierBill(
                    company_id=cid,
                    doc_no=bill_no,
                    supplier_id=sup.id,
                    purchase_order_id=po.id,
                    bill_date=bill_date,
                    due_date=due_date,
                    currency="USD",
                    subtotal_txn=sub,
                    tax_amount_txn=tax,
                    total_amount_txn=tot,
                    total_amount_base=tot,
                    paid_amount_txn=paid_amt,
                    balance_due_txn=bal_due,
                    match_status="MATCHED",
                    status=b_status,
                    created_by=uid,
                    updated_by=uid,
                )
                db.add(bill)
                await db.flush()
                db.add(
                    PurBillLine(
                        company_id=cid,
                        bill_id=bill.id,
                        product_id=prod.id,
                        description=f"{prod.sku} restock",
                        qty=qty,
                        unit_cost_txn=unit_cost,
                        tax_amount_txn=tax,
                        line_total_txn=tot,
                    )
                )
                summary["supplier_bills"] += 1

                b_je = await post_je(
                    bill_date,
                    "SUPPLIER_BILL",
                    bill.id,
                    f"Supplier Bill {bill_no} ({sup.name_en})",
                    [("1310", sub, Decimal("0")), ("1250", tax, Decimal("0")), ("2110", Decimal("0"), tot)],
                )
                bill.journal_entry_id = b_je.id

                if paid_amt > 0:
                    pay_seq += 1
                    p_no = f"VP-{year}-{batch}-{pay_seq:04d}"
                    vp = AccPayment(
                        company_id=cid,
                        doc_no=p_no,
                        payment_type="VENDOR_PAYMENT",
                        partner_type="SUPPLIER",
                        partner_id=sup.id,
                        bank_account_id=bank_aba_id,
                        payment_date=bill_date,
                        currency="USD",
                        amount_txn=paid_amt,
                        amount_base=paid_amt,
                        reference_no=bill_no,
                        created_by=uid,
                        updated_by=uid,
                    )
                    db.add(vp)
                    await db.flush()
                    db.add(
                        AccPaymentAllocation(
                            company_id=cid,
                            payment_id=vp.id,
                            target_type="SUPPLIER_BILL",
                            target_id=bill.id,
                            allocated_txn=paid_amt,
                            allocated_base_at_payment=paid_amt,
                            allocated_base_at_invoice=paid_amt,
                        )
                    )
                    vp_je = await post_je(
                        bill_date,
                        "VENDOR_PAYMENT",
                        vp.id,
                        f"Vendor Payment {p_no} for {bill_no}",
                        [("2110", paid_amt, Decimal("0")), ("1120", Decimal("0"), paid_amt)],
                    )
                    vp.journal_entry_id = vp_je.id
                    summary["payments"] += 1

            # 2) B2B SALES INVOICES ON RANDOM DAYS (4-7 transactions across varied days of month)
            inv_count = rng.randint(4, 7)
            inv_days = sorted(rng.choices(range(1, last_day + 1), k=inv_count))
            for d in inv_days:
                tx_date = date(year, month, d)
                due_date = date(year, month, min(last_day, d + 15))
                cust = rng.choice(customers)
                prod = rng.choice(products)
                qty = Decimal(str(max(1, int(round(rng.randint(2, 9) * season)))))
                unit_price = round_money(prod.sales_price * Decimal(str(round(rng.uniform(0.96, 1.06), 2))))
                sub = round_money(qty * unit_price)
                tax = round_money(sub * Decimal("0.10"))
                tot = round_money(sub + tax)

                paid_ratio = rng.choice([Decimal("1.0"), Decimal("1.0"), Decimal("1.0"), Decimal("0.6"), Decimal("0.0")])
                paid_amt = round_money(tot * paid_ratio)
                bal_due = round_money(tot - paid_amt)
                inv_status = "PAID" if bal_due == 0 else ("PARTIALLY_PAID" if paid_amt > 0 else "POSTED")

                inv_seq += 1
                inv_no = f"INV-{year}-{batch}-{inv_seq:04d}"
                inv = SalesInvoice(
                    company_id=cid,
                    doc_no=inv_no,
                    customer_id=cust.id,
                    invoice_date=tx_date,
                    due_date=due_date,
                    currency="USD",
                    subtotal_txn=sub,
                    tax_amount_txn=tax,
                    total_amount_txn=tot,
                    total_amount_base=tot,
                    paid_amount_txn=paid_amt,
                    balance_due_txn=bal_due,
                    status=inv_status,
                    created_by=uid,
                    updated_by=uid,
                )
                db.add(inv)
                await db.flush()
                db.add(
                    SalesInvoiceLine(
                        company_id=cid,
                        invoice_id=inv.id,
                        product_id=prod.id,
                        description=prod.name_en,
                        qty=qty,
                        unit_price_txn=unit_price,
                        tax_amount_txn=tax,
                        line_total_txn=tot,
                    )
                )
                summary["sales_invoices"] += 1

                cogs_amt = record_stock_move(prod, "DO_OUT", "SALES_INVOICE", inv.id, inv_no, -qty, prod.standard_cost, tx_date)

                s_je = await post_je(
                    tx_date,
                    "SALES_INVOICE",
                    inv.id,
                    f"Tax Invoice {inv_no} ({cust.name_en})",
                    [
                        ("1210", tot, Decimal("0")),
                        ("4100", Decimal("0"), sub),
                        ("2210", Decimal("0"), tax),
                        ("5100", cogs_amt, Decimal("0")),
                        ("1310", Decimal("0"), cogs_amt),
                    ],
                )
                inv.journal_entry_id = s_je.id

                if paid_amt > 0:
                    pay_seq += 1
                    r_no = f"REC-{year}-{batch}-{pay_seq:04d}"
                    rec = AccPayment(
                        company_id=cid,
                        doc_no=r_no,
                        payment_type="RECEIPT",
                        partner_type="CUSTOMER",
                        partner_id=cust.id,
                        bank_account_id=bank_aba_id,
                        payment_date=tx_date,
                        currency="USD",
                        amount_txn=paid_amt,
                        amount_base=paid_amt,
                        reference_no=inv_no,
                        created_by=uid,
                        updated_by=uid,
                    )
                    db.add(rec)
                    await db.flush()
                    db.add(
                        AccPaymentAllocation(
                            company_id=cid,
                            payment_id=rec.id,
                            target_type="SALES_INVOICE",
                            target_id=inv.id,
                            allocated_txn=paid_amt,
                            allocated_base_at_payment=paid_amt,
                            allocated_base_at_invoice=paid_amt,
                        )
                    )
                    r_je = await post_je(
                        tx_date,
                        "CUSTOMER_RECEIPT",
                        rec.id,
                        f"Receipt {r_no} against {inv_no}",
                        [("1120", paid_amt, Decimal("0")), ("1210", Decimal("0"), paid_amt)],
                    )
                    rec.journal_entry_id = r_je.id
                    summary["payments"] += 1

            # 3) POS COUNTER SALES & KHQR TRANSACTIONS ON RANDOM DAYS (5-9 orders per month)
            pos_days = sorted(rng.choices(range(1, last_day + 1), k=rng.randint(5, 9)))
            shift_day = pos_days[0]
            shift_seq += 1
            shift_dt = datetime(year, month, shift_day, 8, 30, tzinfo=timezone.utc)
            shift = PosShift(
                company_id=cid,
                shift_no=f"SH-{year}-{batch}-{shift_seq:04d}",
                terminal_id=term.id,
                cashier_id=uid,
                opened_at=shift_dt,
                closed_at=datetime(year, month, last_day, 20, 0, tzinfo=timezone.utc),
                opening_float_usd=Decimal("100.0000"),
                opening_float_khr=Decimal("200000.00"),
                status="CLOSED",
                created_by=uid,
                updated_by=uid,
            )
            db.add(shift)
            await db.flush()

            for d in pos_days:
                tx_date = date(year, month, d)
                prod = rng.choice(products[1:] if len(products) > 1 else products)
                qty = Decimal(str(rng.randint(1, 5)))
                sub = round_money(qty * prod.sales_price)
                tax = round_money(sub * Decimal("0.10"))
                tot = round_money(sub + tax)
                tot_khr = (tot * Decimal("4050")).quantize(Decimal("100"))
                use_khqr = rng.random() < 0.45
                paid_khqr = tot if use_khqr else Decimal("0.0000")
                paid_cash = Decimal("0.0000") if use_khqr else tot

                pos_seq += 1
                pos_no = f"POS-{year}-{batch}-{pos_seq:04d}"
                po_order = PosOrder(
                    company_id=cid,
                    doc_no=pos_no,
                    client_uuid=uuid.uuid4(),
                    shift_id=shift.id,
                    fx_rate_usd_khr=Decimal("4050.00000000"),
                    subtotal_usd=sub,
                    tax_usd=tax,
                    total_usd=tot,
                    total_khr=tot_khr,
                    paid_usd=paid_cash,
                    paid_khqr_usd=paid_khqr,
                    payment_breakdown={"cash_usd": str(paid_cash), "khqr_usd": str(paid_khqr)},
                    status="POSTED",
                    created_by=uid,
                    updated_by=uid,
                )
                db.add(po_order)
                await db.flush()
                cogs_amt = record_stock_move(prod, "POS_OUT", "POS_ORDER", po_order.id, pos_no, -qty, prod.standard_cost, tx_date)
                db.add(
                    PosOrderLine(
                        company_id=cid,
                        pos_order_id=po_order.id,
                        product_id=prod.id,
                        qty=qty,
                        unit_price_usd=prod.sales_price,
                        tax_amount_usd=tax,
                        line_total_usd=tot,
                        cogs_base=cogs_amt,
                    )
                )
                summary["pos_orders"] += 1

                tender_acct = "1130" if use_khqr else "1110"
                pos_je = await post_je(
                    tx_date,
                    "POS_ORDER",
                    po_order.id,
                    f"POS Sale {pos_no} ({'KHQR' if use_khqr else 'Cash USD'})",
                    [
                        (tender_acct, tot, Decimal("0")),
                        ("4100", Decimal("0"), sub),
                        ("2210", Decimal("0"), tax),
                        ("5100", cogs_amt, Decimal("0")),
                        ("1310", Decimal("0"), cogs_amt),
                    ],
                )
                po_order.journal_entry_id = pos_je.id

            # 4) OPERATING EXPENSES ON RANDOM DAYS (3-5 claims per month)
            exp_days = sorted(rng.sample(range(1, last_day + 1), rng.randint(3, 5)))
            for d in exp_days:
                tx_date = date(year, month, d)
                cat, cat_desc = rng.choice(EXPENSE_TOPICS)
                amt = round_money(Decimal(str(rng.uniform(140.0, 920.0) * season)))
                exp_seq += 1
                exp_no = f"EXP-{year}-{batch}-{exp_seq:04d}"
                exp_rec = ExpClaim(
                    company_id=cid,
                    doc_no=exp_no,
                    employee_id=emp.id if emp else None,
                    cost_center_id=cc.id if cc else None,
                    expense_account_id=accts["6210"],
                    claim_date=tx_date,
                    category=cat,
                    description=f"{cat_desc} ({year}-{month:02d})",
                    currency="USD",
                    amount_txn=amt,
                    total_base=amt,
                    status="PAID",
                    approved_by=uid,
                    created_by=uid,
                    updated_by=uid,
                )
                db.add(exp_rec)
                await db.flush()
                summary["expense_claims"] += 1

                e_je = await post_je(
                    tx_date,
                    "EXPENSE_CLAIM",
                    exp_rec.id,
                    f"Expense {exp_no}: {cat_desc}",
                    [("6210", amt, Decimal("0")), ("1120", Decimal("0"), amt)],
                )
                exp_rec.journal_entry_id = e_je.id

        await db.commit()

    # Clear dashboard Redis cache so updated 12-month numbers show immediately
    try:
        cache = await redis_manager.get_client()
        keys = await cache.keys("dash:*")
        if keys:
            await cache.delete(*keys)
    except Exception:
        pass

    return {"status": "generated", **summary}


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate 1-year randomized monthly ERP transactions")
    parser.add_argument("--year", type=int, default=2026)
    parser.add_argument("--batch", type=str, default="R26")
    parser.add_argument("--seed", type=int, default=20261206)
    args = parser.parse_args()
    res = asyncio.run(generate_year_data(year=args.year, batch=args.batch, seed=args.seed))
    print(res)


if __name__ == "__main__":
    main()
