import asyncio
import calendar
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Iterable

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.decimal_utils import ZERO_MONEY, round_khr_cash, round_money
from app.core.redis_client import redis_manager
from app.db.session import AsyncSessionLocal
from app.modules.accounting.engine import JournalLineInput, post_journal_entry, record_ar_ap_payment
from app.modules.accounting.models import AccAccount, AccBankAccount, AccFiscalPeriod
from app.modules.admin.models import SysSetting
from app.modules.admin.service import next_document_number
from app.modules.approvals.models import AprInstance
from app.modules.auth.models import AuthUser
from app.modules.crm.models import CrmCustomer
from app.modules.expenses.models import ExpBudget, ExpClaim
from app.modules.fixed_assets.models import FamAsset
from app.modules.hr.models import HrEmployee
from app.modules.inventory.engine import issue_stock, receive_stock
from app.modules.inventory.models import WmsWarehouse
from app.modules.manufacturing.models import MfgBom, MfgBomLine, MfgWorkOrder
from app.modules.mdm.models import MdmProduct, MdmUom
from app.modules.org.models import OrgBranch, OrgCompany, OrgCostCenter
from app.modules.payroll.engine import compute_cambodia_payroll_line
from app.modules.payroll.models import PayPayslip, PayRun, PayStatutoryConfig
from app.modules.pos.models import PosOrder, PosOrderLine, PosShift, PosTerminal
from app.modules.projects.models import PrjProject
from app.modules.purchasing.models import (
    PurBillLine,
    PurGoodsReceipt,
    PurGrnLine,
    PurOrder,
    PurOrderLine,
    PurSupplier,
    PurSupplierBill,
)
from app.modules.sales.models import (
    SalesDelivery,
    SalesDeliveryLine,
    SalesInvoice,
    SalesInvoiceLine,
    SalesOrder,
    SalesOrderLine,
)
from app.seed import seed_initial_data


async def _get_or_create_branch(
    db: AsyncSession, company_id: uuid.UUID, code: str, name_en: str, name_km: str, phone: str
) -> OrgBranch:
    row = (await db.execute(select(OrgBranch).where(OrgBranch.company_id == company_id, OrgBranch.code == code))).scalar_one_or_none()
    if row:
        return row
    row = OrgBranch(company_id=company_id, code=code, name_en=name_en, name_km=name_km, phone=phone)
    db.add(row)
    await db.flush()
    return row


async def _get_or_create_warehouse(
    db: AsyncSession, company_id: uuid.UUID, branch: OrgBranch, code: str, name_en: str, name_km: str
) -> WmsWarehouse:
    row = (await db.execute(select(WmsWarehouse).where(WmsWarehouse.company_id == company_id, WmsWarehouse.code == code))).scalar_one_or_none()
    if row:
        return row
    row = WmsWarehouse(company_id=company_id, branch_id=branch.id, code=code, name_en=name_en, name_km=name_km)
    db.add(row)
    await db.flush()
    if not branch.default_warehouse_id:
        branch.default_warehouse_id = row.id
    return row


async def _get_or_create_product(db: AsyncSession, company_id: uuid.UUID, sku: str, **kwargs) -> MdmProduct:
    row = (await db.execute(select(MdmProduct).where(MdmProduct.company_id == company_id, MdmProduct.sku == sku))).scalar_one_or_none()
    if row:
        return row
    row = MdmProduct(company_id=company_id, sku=sku, **kwargs)
    db.add(row)
    await db.flush()
    return row


async def _get_or_create_customer(db: AsyncSession, company_id: uuid.UUID, code: str, **kwargs) -> CrmCustomer:
    row = (await db.execute(select(CrmCustomer).where(CrmCustomer.company_id == company_id, CrmCustomer.customer_code == code))).scalar_one_or_none()
    if row:
        return row
    row = CrmCustomer(company_id=company_id, customer_code=code, **kwargs)
    db.add(row)
    await db.flush()
    return row


async def _get_or_create_supplier(db: AsyncSession, company_id: uuid.UUID, code: str, **kwargs) -> PurSupplier:
    row = (await db.execute(select(PurSupplier).where(PurSupplier.company_id == company_id, PurSupplier.supplier_code == code))).scalar_one_or_none()
    if row:
        return row
    row = PurSupplier(company_id=company_id, supplier_code=code, **kwargs)
    db.add(row)
    await db.flush()
    return row


async def _get_or_create_employee(db: AsyncSession, company_id: uuid.UUID, emp_code: str, **kwargs) -> HrEmployee:
    row = (await db.execute(select(HrEmployee).where(HrEmployee.company_id == company_id, HrEmployee.emp_code == emp_code))).scalar_one_or_none()
    if row:
        return row
    row = HrEmployee(company_id=company_id, emp_code=emp_code, **kwargs)
    db.add(row)
    await db.flush()
    return row


async def _get_or_create_asset(db: AsyncSession, company_id: uuid.UUID, asset_code: str, **kwargs) -> FamAsset:
    row = (await db.execute(select(FamAsset).where(FamAsset.company_id == company_id, FamAsset.asset_code == asset_code))).scalar_one_or_none()
    if row:
        return row
    row = FamAsset(company_id=company_id, asset_code=asset_code, **kwargs)
    db.add(row)
    await db.flush()
    return row


async def _ensure_year_periods(db: AsyncSession, company_id: uuid.UUID, year: int) -> None:
    existing = (
        await db.execute(
            select(AccFiscalPeriod).where(AccFiscalPeriod.company_id == company_id, AccFiscalPeriod.fiscal_year == year)
        )
    ).scalars().all()
    if len(existing) == 12:
        return
    existing_nums = {p.period_number for p in existing}
    for month in range(1, 13):
        if month in existing_nums:
            continue
        last_day = calendar.monthrange(year, month)[1]
        db.add(
            AccFiscalPeriod(
                company_id=company_id,
                fiscal_year=year,
                period_number=month,
                period_code=f"{year}-{month:02d}",
                start_date=date(year, month, 1),
                end_date=date(year, month, last_day),
                status="OPEN",
            )
        )
    await db.flush()


async def _ensure_master_context(db: AsyncSession) -> dict:
    comp = (await db.execute(select(OrgCompany).where(OrgCompany.code == "ICT-BMC"))).scalar_one()
    admin = (await db.execute(select(AuthUser).where(AuthUser.company_id == comp.id, AuthUser.username == "admin"))).scalar_one()
    finance = (await db.execute(select(AuthUser).where(AuthUser.company_id == comp.id, AuthUser.username == "finance"))).scalar_one()
    accountant = (await db.execute(select(AuthUser).where(AuthUser.company_id == comp.id, AuthUser.username == "accountant"))).scalar_one()
    cashier = (await db.execute(select(AuthUser).where(AuthUser.company_id == comp.id, AuthUser.username == "cashier"))).scalar_one()
    payroll_off = (await db.execute(select(AuthUser).where(AuthUser.company_id == comp.id, AuthUser.username == "payroll"))).scalar_one()

    hq_branch = (await db.execute(select(OrgBranch).where(OrgBranch.company_id == comp.id, OrgBranch.code == "PP-HQ"))).scalar_one()
    wh_main = (await db.execute(select(WmsWarehouse).where(WmsWarehouse.company_id == comp.id, WmsWarehouse.code == "WH-MAIN"))).scalar_one()
    cc_hq = (await db.execute(select(OrgCostCenter).where(OrgCostCenter.company_id == comp.id, OrgCostCenter.code == "CC-HQ"))).scalar_one()
    uom_pcs = (await db.execute(select(MdmUom).where(MdmUom.company_id == comp.id, MdmUom.code == "PCS"))).scalar_one()
    aba_bank = (await db.execute(select(AccBankAccount).where(AccBankAccount.company_id == comp.id, AccBankAccount.code == "ABA-USD"))).scalar_one()
    terminal = (await db.execute(select(PosTerminal).where(PosTerminal.company_id == comp.id, PosTerminal.code == "POS-01"))).scalar_one()
    rent_acct = (await db.execute(select(AccAccount).where(AccAccount.company_id == comp.id, AccAccount.code == "6210"))).scalar_one()

    sr_branch = await _get_or_create_branch(db, comp.id, "SR-BR", "Siem Reap Branch", "សាខាសៀមរាប", "+855 63 900 200")
    await _get_or_create_warehouse(db, comp.id, sr_branch, "WH-SR", "Siem Reap Warehouse", "ឃ្លាំងសៀមរាប")

    lap = (await db.execute(select(MdmProduct).where(MdmProduct.company_id == comp.id, MdmProduct.sku == "LAP-001"))).scalar_one()
    prn = (await db.execute(select(MdmProduct).where(MdmProduct.company_id == comp.id, MdmProduct.sku == "PRN-002"))).scalar_one()
    scn = await _get_or_create_product(
        db, comp.id, "SCN-003",
        barcode="884710000003", name_en="2D Wireless Barcode Scanner", name_km="ម៉ាស៊ីនស្កេនបាកូដ 2D",
        base_uom_id=uom_pcs.id, costing_method="WAC", sales_price=Decimal("75.0000"), standard_cost=Decimal("42.0000"), reorder_point=Decimal("8.000000"),
    )
    pos_hw = await _get_or_create_product(
        db, comp.id, "POS-004",
        barcode="884710000004", name_en="Dual-Screen Touch POS Terminal", name_km="ម៉ាស៊ីន POS អេក្រង់ភ្លោះ",
        base_uom_id=uom_pcs.id, costing_method="FIFO", sales_price=Decimal("520.0000"), standard_cost=Decimal("340.0000"), reorder_point=Decimal("4.000000"),
    )
    rolls = await _get_or_create_product(
        db, comp.id, "ROL-005",
        barcode="884710000005", name_en="80mm Thermal Paper Box (50 Rolls)", name_km="ក្រដាសវិក្កយបត្រ 80mm (១កេស)",
        base_uom_id=uom_pcs.id, costing_method="WAC", sales_price=Decimal("28.0000"), standard_cost=Decimal("16.0000"), reorder_point=Decimal("15.000000"),
    )
    router = await _get_or_create_product(
        db, comp.id, "RTR-006",
        barcode="884710000006", name_en="Enterprise Dual-WAN Router", name_km="រ៉ោតទ័រ Dual-WAN សហគ្រាស",
        base_uom_id=uom_pcs.id, costing_method="WAC", sales_price=Decimal("185.0000"), standard_cost=Decimal("110.0000"), reorder_point=Decimal("5.000000"),
    )

    c1 = (await db.execute(select(CrmCustomer).where(CrmCustomer.company_id == comp.id, CrmCustomer.customer_code == "CUST-00001"))).scalar_one()
    c2 = await _get_or_create_customer(db, comp.id, "CUST-00002", branch_id=hq_branch.id, name_en="Angkor Retail Mart", name_km="ផ្សារទំនើបអង្គរ", phone="+855 12 334 556", vat_tin="K001-200300400", credit_limit_base=Decimal("25000.0000"))
    c3 = await _get_or_create_customer(db, comp.id, "CUST-00003", branch_id=sr_branch.id, name_en="Sihanouk Logistics Co.", name_km="ក្រុមហ៊ុនដឹកជញ្ជូនព្រះសីហនុ", phone="+855 16 778 899", vat_tin="K002-500600700", credit_limit_base=Decimal("18000.0000"))
    c4 = await _get_or_create_customer(db, comp.id, "CUST-00004", branch_id=hq_branch.id, name_en="Phnom Penh Tech Hub", name_km="មជ្ឈមណ្ឌលបច្ចេកវិទ្យាភ្នំពេញ", phone="+855 92 445 667", vat_tin="K001-889900112", credit_limit_base=Decimal("30000.0000"))

    s1 = (await db.execute(select(PurSupplier).where(PurSupplier.company_id == comp.id, PurSupplier.supplier_code == "SUP-00001"))).scalar_one()
    s2 = await _get_or_create_supplier(db, comp.id, "SUP-00002", name_en="ASEAN Hardware Import Ltd.", name_km="នាំចូលសម្ភារៈអាស៊ាន", phone="+855 23 881 220", vat_tin="K004-400500600")
    s3 = await _get_or_create_supplier(db, comp.id, "SUP-00003", name_en="Khmer Office Solutions", name_km="ដំណោះស្រាយការិយាល័យខ្មែរ", phone="+855 23 772 330", vat_tin="K005-500600700")

    await _get_or_create_employee(db, comp.id, "EMP-002", branch_id=hq_branch.id, full_name_en="Sokha Chea", full_name_km="ជា សុខា", position_title="Finance Manager", nssf_no="NSSF-10029385", tax_dependents=2, join_date=date(2024, 3, 1), base_salary_usd=Decimal("1800.0000"), default_allowance_usd=Decimal("150.0000"))
    await _get_or_create_employee(db, comp.id, "EMP-003", branch_id=hq_branch.id, full_name_en="Bopha Keo", full_name_km="កែវ បុប្ផា", position_title="Senior Cashier", nssf_no="NSSF-10029386", tax_dependents=0, join_date=date(2025, 2, 10), base_salary_usd=Decimal("550.0000"), default_allowance_usd=Decimal("50.0000"))
    await _get_or_create_employee(db, comp.id, "EMP-004", branch_id=hq_branch.id, full_name_en="Vannak Mao", full_name_km="ម៉ៅ វណ្ណៈ", position_title="Warehouse Supervisor", nssf_no="NSSF-10029387", tax_dependents=1, join_date=date(2024, 7, 1), base_salary_usd=Decimal("720.0000"), default_allowance_usd=Decimal("60.0000"))
    await _get_or_create_employee(db, comp.id, "EMP-005", branch_id=sr_branch.id, full_name_en="Sreypov Lim", full_name_km="លឹម ស្រីពៅ", position_title="Sales Executive", nssf_no="NSSF-10029388", tax_dependents=0, join_date=date(2025, 6, 1), base_salary_usd=Decimal("650.0000"), default_allowance_usd=Decimal("80.0000"))

    all_emps = (await db.execute(select(HrEmployee).where(HrEmployee.company_id == comp.id))).scalars().all()
    stat_cfg = (await db.execute(select(PayStatutoryConfig).where(PayStatutoryConfig.company_id == comp.id))).scalars().first()

    fa1 = await _get_or_create_asset(db, comp.id, "FA-2026-00001", branch_id=hq_branch.id, name_en="Isuzu Delivery Van", name_km="រថយន្តដឹកទំនិញ Isuzu", category="VEHICLES", acquisition_date=date(2024, 1, 1), acquisition_cost_base=Decimal("24000.0000"), salvage_value_base=Decimal("4000.0000"), useful_life_months=60)
    fa2 = await _get_or_create_asset(db, comp.id, "FA-2026-00002", branch_id=hq_branch.id, name_en="Warehouse Electric Forklift", name_km="រថយន្តលើកទំនិញឃ្លាំង", category="EQUIPMENT", acquisition_date=date(2024, 1, 1), acquisition_cost_base=Decimal("12000.0000"), salvage_value_base=Decimal("2000.0000"), useful_life_months=60)

    bom = (await db.execute(select(MfgBom).where(MfgBom.company_id == comp.id, MfgBom.bom_code == "BOM-POS-KIT"))).scalar_one_or_none()
    if not bom:
        bom = MfgBom(
            company_id=comp.id,
            bom_code="BOM-POS-KIT",
            product_id=pos_hw.id,
            output_qty=Decimal("1.000000"),
            lines=[
                MfgBomLine(company_id=comp.id, component_product_id=prn.id, qty_required=Decimal("1.000000")),
                MfgBomLine(company_id=comp.id, component_product_id=scn.id, qty_required=Decimal("1.000000")),
            ],
        )
        db.add(bom)
        await db.flush()

    return {
        "comp": comp,
        "admin": admin,
        "finance": finance,
        "accountant": accountant,
        "cashier": cashier,
        "payroll_off": payroll_off,
        "hq_branch": hq_branch,
        "wh_main": wh_main,
        "cc_hq": cc_hq,
        "aba_bank": aba_bank,
        "terminal": terminal,
        "rent_acct": rent_acct,
        "lap": lap,
        "prn": prn,
        "scn": scn,
        "pos_hw": pos_hw,
        "rolls": rolls,
        "router": router,
        "customers": [c1, c2, c3, c4],
        "suppliers": [s1, s2, s3],
        "all_emps": all_emps,
        "stat_cfg": stat_cfg,
        "fa1": fa1,
        "fa2": fa2,
        "bom": bom,
    }


def _year_quantities(year: int, month: int) -> dict[str, int]:
    """Return monthly PO, B2B SO, and POS quantities ensuring PO >= SO + POS each month."""
    if year == 2024:
        return {
            "po_lap": 10 + (month // 2),
            "po_prn": 14 + month,
            "po_scn": 16 + month,
            "po_pos": 6 + (month // 3),
            "po_rol": 25,
            "po_rtr": 8 + (month // 2),
            "so_lap": 8 + (month // 2),
            "so_prn": 12 + month,
            "so_scn": 8 + (month // 2),
            "so_pos": 5 + (month // 3),
            "so_rtr": 7 + (month // 2),
            "pos_scn": 4,
            "pos_rol": 18,
            "exp_base": 1250,
        }
    if year == 2025:
        return {
            "po_lap": 13 + (month // 2),
            "po_prn": 18 + month,
            "po_scn": 20 + month,
            "po_pos": 8 + (month // 3),
            "po_rol": 30,
            "po_rtr": 10 + (month // 2),
            "so_lap": 12 + (month // 2),
            "so_prn": 16 + month,
            "so_scn": 12 + (month // 2),
            "so_pos": 7 + (month // 3),
            "so_rtr": 9 + (month // 2),
            "pos_scn": 5,
            "pos_rol": 22,
            "exp_base": 1350,
        }
    # 2026 baseline (keeps Dec 2026 low-stock & open AR/AP behavior)
    return {
        "po_lap": 6 + (month // 2),
        "po_prn": 8 + month,
        "po_scn": 10 + month,
        "po_pos": 4 + (month // 3),
        "po_rol": 20 if month < 12 else 0,
        "po_rtr": 5 + (month // 2),
        "so_lap": max(4, (6 + (month // 2)) - 2),
        "so_prn": max(5, (8 + month) - 3),
        "so_scn": 0,
        "so_pos": max(2, (4 + (month // 3)) - 1),
        "so_rtr": max(3, (5 + (month // 2)) - 2),
        "pos_scn": 4,
        "pos_rol": 19 if month == 11 else 10,
        "exp_base": 1450,
    }


async def _seed_single_year(db: AsyncSession, ctx: dict, year: int) -> bool:
    comp = ctx["comp"]
    marker = (
        await db.execute(
            select(SysSetting).where(SysSetting.company_id == comp.id, SysSetting.setting_key == f"year_{year}_seeded")
        )
    ).scalar_one_or_none()
    if marker:
        return False

    await _ensure_year_periods(db, comp.id, year)

    admin = ctx["admin"]
    finance = ctx["finance"]
    accountant = ctx["accountant"]
    cashier = ctx["cashier"]
    payroll_off = ctx["payroll_off"]
    hq_branch = ctx["hq_branch"]
    wh_main = ctx["wh_main"]
    cc_hq = ctx["cc_hq"]
    aba_bank = ctx["aba_bank"]
    terminal = ctx["terminal"]
    rent_acct = ctx["rent_acct"]
    lap, prn, scn, pos_hw, rolls, router = ctx["lap"], ctx["prn"], ctx["scn"], ctx["pos_hw"], ctx["rolls"], ctx["router"]
    customers_rot = ctx["customers"]
    suppliers_rot = ctx["suppliers"]
    all_emps = ctx["all_emps"]
    stat_cfg = ctx["stat_cfg"]
    fa1, fa2 = ctx["fa1"], ctx["fa2"]
    bom = ctx["bom"]
    is_current_year = year == 2026

    # Year-specific budget, projects & work order
    budget = ExpBudget(
        company_id=comp.id,
        name=f"{year} HQ Operating Budget",
        fiscal_year=year,
        cost_center_id=cc_hq.id,
        account_id=rent_acct.id,
        enforcement_mode="STRICT",
        budget_amount_base=Decimal("30000.0000"),
    )
    db.add(budget)

    prj_status = "ACTIVE" if is_current_year else "COMPLETED"
    c2, c3 = customers_rot[1], customers_rot[2]
    db.add_all(
        [
            PrjProject(
                company_id=comp.id,
                project_code=f"PRJ-{year}-00001",
                name_en=f"Angkor Mart POS Rollout ({year})",
                customer_id=c2.id,
                budget_base=Decimal("18000.0000"),
                start_date=date(year, 3, 1),
                status=prj_status,
            ),
            PrjProject(
                company_id=comp.id,
                project_code=f"PRJ-{year}-00002",
                name_en=f"Sihanouk Port ERP Integration ({year})",
                customer_id=c3.id,
                budget_base=Decimal("24000.0000"),
                start_date=date(year, 7, 1),
                status=prj_status,
            ),
            MfgWorkOrder(
                company_id=comp.id,
                branch_id=hq_branch.id,
                doc_no=f"WO-MFG-{year}-00001",
                bom_id=bom.id,
                warehouse_id=wh_main.id,
                planned_qty=Decimal("5.000000"),
                completed_qty=Decimal("5.000000"),
                due_date=date(year, 6, 15),
                status="COMPLETED",
            ),
        ]
    )

    if year == 2024:
        await post_journal_entry(
            db,
            company_id=comp.id,
            branch_id=hq_branch.id,
            actor_id=admin.id,
            posting_date=date(2024, 1, 1),
            description="Initial Working Capital Injection (2024-01-01)",
            lines=[
                JournalLineInput(account_code="1120", debit_base=Decimal("50000.0000")),
                JournalLineInput(account_code="3100", credit_base=Decimal("50000.0000")),
            ],
            source_type="OPENING_BALANCE",
            source_id=uuid.uuid5(comp.id, "2024-opening"),
        )
    elif year == 2026:
        await post_journal_entry(
            db,
            company_id=comp.id,
            branch_id=hq_branch.id,
            actor_id=admin.id,
            posting_date=date(2026, 1, 1),
            description="Opening Capital & Fixed Assets (2026-01-01)",
            lines=[
                JournalLineInput(account_code="1120", debit_base=Decimal("85000.0000")),
                JournalLineInput(account_code="1110", debit_base=Decimal("5000.0000")),
                JournalLineInput(account_code="1520", debit_base=Decimal("36000.0000")),
                JournalLineInput(account_code="3100", credit_base=Decimal("126000.0000")),
            ],
            source_type="OPENING_BALANCE",
            source_id=uuid.uuid5(comp.id, "2026-opening"),
        )

    for m in range(1, 13):
        po_date = date(year, m, 3)
        grn_date = date(year, m, 5)
        bill_date = date(year, m, 6)
        sale_date = date(year, m, 15)
        pos_date = date(year, m, 20)
        exp_date = date(year, m, 25)
        pay_date = date(year, m, 28)

        q = _year_quantities(year, m)
        sup = suppliers_rot[(m - 1) % len(suppliers_rot)]
        cust = customers_rot[(m - 1) % len(customers_rot)]

        # --- A. PURCHASING: PO -> GRN -> 3-Way Bill -> Payment ---
        po_items = [
            (lap, Decimal(q["po_lap"]), Decimal("720.0000")),
            (prn, Decimal(q["po_prn"]), Decimal("78.0000")),
            (scn, Decimal(q["po_scn"]), Decimal("40.0000")),
            (pos_hw, Decimal(q["po_pos"]), Decimal("335.0000")),
            (router, Decimal(q["po_rtr"]), Decimal("108.0000")),
        ]
        if q["po_rol"] > 0:
            po_items.append((rolls, Decimal(q["po_rol"]), Decimal("15.0000")))

        po_no = await next_document_number(db, comp.id, "PO", prefix="PO", year=year)
        po_sub = ZERO_MONEY
        po_tax = ZERO_MONEY
        po_lines_objs = []
        for prod, qty, ucost in po_items:
            net = round_money(qty * ucost)
            tax = round_money(net * Decimal("0.10"))
            po_sub = round_money(po_sub + net)
            po_tax = round_money(po_tax + tax)
            po_lines_objs.append(
                PurOrderLine(
                    company_id=comp.id,
                    product_id=prod.id,
                    qty_ordered=qty,
                    qty_received=qty,
                    qty_billed=qty,
                    unit_cost_txn=ucost,
                    tax_rate_pct=Decimal("10.000"),
                    line_total_txn=round_money(net + tax),
                    created_by=admin.id,
                    updated_by=admin.id,
                )
            )
        po_tot = round_money(po_sub + po_tax)
        po = PurOrder(
            company_id=comp.id,
            branch_id=hq_branch.id,
            doc_no=po_no,
            supplier_id=sup.id,
            warehouse_id=wh_main.id,
            order_date=po_date,
            currency="USD",
            fx_rate_to_base=Decimal("1.00000000"),
            subtotal_txn=po_sub,
            tax_txn=po_tax,
            total_txn=po_tot,
            total_base=po_tot,
            status="RECEIVED",
            created_by=admin.id,
            updated_by=finance.id,
            lines=po_lines_objs,
        )
        db.add(po)
        await db.flush()

        grn_no = await next_document_number(db, comp.id, "GRN", prefix="GRN", year=year)
        grn = PurGoodsReceipt(
            company_id=comp.id,
            branch_id=hq_branch.id,
            doc_no=grn_no,
            purchase_order_id=po.id,
            warehouse_id=wh_main.id,
            receipt_date=grn_date,
            status="POSTED",
            total_cost_base=po_sub,
            created_by=admin.id,
            updated_by=admin.id,
        )
        db.add(grn)
        await db.flush()
        for pol in po.lines:
            db.add(
                PurGrnLine(
                    company_id=comp.id,
                    grn_id=grn.id,
                    purchase_order_line_id=pol.id,
                    product_id=pol.product_id,
                    qty_received=pol.qty_ordered,
                    qty_accepted=pol.qty_ordered,
                    unit_cost_base=pol.unit_cost_txn,
                    created_by=admin.id,
                    updated_by=admin.id,
                )
            )
            await receive_stock(
                db,
                company_id=comp.id,
                branch_id=hq_branch.id,
                warehouse_id=wh_main.id,
                product_id=pol.product_id,
                actor_id=admin.id,
                qty=pol.qty_ordered,
                unit_cost_base=pol.unit_cost_txn,
                txn_type="GRN_IN",
                doc_type="GRN",
                doc_id=grn.id,
                doc_no=grn_no,
            )
        grn_je = await post_journal_entry(
            db,
            company_id=comp.id,
            branch_id=hq_branch.id,
            actor_id=admin.id,
            posting_date=grn_date,
            description=f"GRN Receipt {grn_no}",
            lines=[
                JournalLineInput(account_code="1310", debit_base=po_sub),
                JournalLineInput(account_code="2120", credit_base=po_sub),
            ],
            source_type="GRN",
            source_id=grn.id,
        )
        grn.journal_entry_id = grn_je.id

        bill_no = await next_document_number(db, comp.id, "BILL", prefix="BILL", year=year)
        bill = PurSupplierBill(
            company_id=comp.id,
            branch_id=hq_branch.id,
            doc_no=bill_no,
            supplier_id=sup.id,
            purchase_order_id=po.id,
            grn_id=grn.id,
            bill_date=bill_date,
            due_date=pay_date,
            currency="USD",
            fx_rate_to_base=Decimal("1.00000000"),
            subtotal_txn=po_sub,
            tax_amount_txn=po_tax,
            total_amount_txn=po_tot,
            total_amount_base=po_tot,
            paid_amount_txn=ZERO_MONEY,
            balance_due_txn=po_tot,
            match_status="MATCHED",
            status="POSTED",
            created_by=accountant.id,
            updated_by=finance.id,
            lines=[
                PurBillLine(
                    company_id=comp.id,
                    product_id=pol.product_id,
                    purchase_order_line_id=pol.id,
                    qty=pol.qty_ordered,
                    unit_cost_txn=pol.unit_cost_txn,
                    tax_rate_pct=Decimal("10.000"),
                    tax_amount_txn=round_money(pol.qty_ordered * pol.unit_cost_txn * Decimal("0.10")),
                    line_total_txn=pol.line_total_txn,
                    created_by=accountant.id,
                    updated_by=accountant.id,
                )
                for pol in po.lines
            ],
        )
        db.add(bill)
        await db.flush()
        bill_je = await post_journal_entry(
            db,
            company_id=comp.id,
            branch_id=hq_branch.id,
            actor_id=finance.id,
            posting_date=bill_date,
            description=f"Supplier Bill {bill_no}",
            lines=[
                JournalLineInput(account_code="2120", debit_base=po_sub),
                JournalLineInput(account_code="1250", debit_base=po_tax),
                JournalLineInput(account_code="2110", credit_base=po_tot, partner_type="SUPPLIER", partner_id=sup.id),
            ],
            source_type="SUPPLIER_BILL",
            source_id=bill.id,
        )
        bill.journal_entry_id = bill_je.id
        if (not is_current_year) or m <= 11:
            await record_ar_ap_payment(
                db,
                company_id=comp.id,
                branch_id=hq_branch.id,
                actor_id=finance.id,
                payment_type="VENDOR_PAYMENT",
                partner_type="SUPPLIER",
                partner_id=sup.id,
                bank_account_id=aba_bank.id,
                payment_date=pay_date,
                currency="USD",
                fx_rate_to_base=Decimal("1.00000000"),
                amount_txn=po_tot,
                allocations=[{"target_id": bill.id, "allocated_txn": po_tot}],
            )

        # --- B. B2B SALES: SO -> Delivery -> Tax Invoice -> Receipt ---
        so_items = [
            (lap, Decimal(q["so_lap"])),
            (prn, Decimal(q["so_prn"])),
            (pos_hw, Decimal(q["so_pos"])),
            (router, Decimal(q["so_rtr"])),
        ]
        if q["so_scn"] > 0:
            so_items.append((scn, Decimal(q["so_scn"])))

        so_no = await next_document_number(db, comp.id, "SO", prefix="SO", year=year)
        so_sub = ZERO_MONEY
        so_tax = ZERO_MONEY
        so_lines_objs = []
        for prod, qty in so_items:
            net = round_money(qty * prod.sales_price)
            tax = round_money(net * Decimal("0.10"))
            so_sub = round_money(so_sub + net)
            so_tax = round_money(so_tax + tax)
            so_lines_objs.append(
                SalesOrderLine(
                    company_id=comp.id,
                    product_id=prod.id,
                    qty_ordered=qty,
                    qty_delivered=qty,
                    qty_invoiced=qty,
                    unit_price_txn=prod.sales_price,
                    tax_rate_pct=Decimal("10.000"),
                    line_total_txn=round_money(net + tax),
                    created_by=admin.id,
                    updated_by=admin.id,
                )
            )
        so_tot = round_money(so_sub + so_tax)
        so = SalesOrder(
            company_id=comp.id,
            branch_id=hq_branch.id,
            doc_no=so_no,
            customer_id=cust.id,
            warehouse_id=wh_main.id,
            order_date=sale_date,
            currency="USD",
            fx_rate_to_base=Decimal("1.00000000"),
            subtotal_txn=so_sub,
            tax_txn=so_tax,
            total_txn=so_tot,
            total_base=so_tot,
            status="DELIVERED",
            created_by=admin.id,
            updated_by=admin.id,
            lines=so_lines_objs,
        )
        db.add(so)
        await db.flush()

        do_no = await next_document_number(db, comp.id, "DO", prefix="DO", year=year)
        do = SalesDelivery(
            company_id=comp.id,
            branch_id=hq_branch.id,
            doc_no=do_no,
            sales_order_id=so.id,
            warehouse_id=wh_main.id,
            delivery_date=sale_date,
            status="POSTED",
            created_by=admin.id,
            updated_by=admin.id,
        )
        db.add(do)
        await db.flush()
        total_cogs = ZERO_MONEY
        for sol in so.lines:
            cogs = await issue_stock(
                db,
                company_id=comp.id,
                branch_id=hq_branch.id,
                warehouse_id=wh_main.id,
                product_id=sol.product_id,
                actor_id=admin.id,
                qty=sol.qty_ordered,
                txn_type="DO_OUT",
                doc_type="DELIVERY_ORDER",
                doc_id=do.id,
                doc_no=do_no,
            )
            total_cogs = round_money(total_cogs + cogs)
            db.add(
                SalesDeliveryLine(
                    company_id=comp.id,
                    delivery_id=do.id,
                    sales_order_line_id=sol.id,
                    product_id=sol.product_id,
                    qty_delivered=sol.qty_ordered,
                    cogs_unit_base=round_money(cogs / sol.qty_ordered),
                    created_by=admin.id,
                    updated_by=admin.id,
                )
            )
        do.total_cogs_base = total_cogs
        do_je = await post_journal_entry(
            db,
            company_id=comp.id,
            branch_id=hq_branch.id,
            actor_id=admin.id,
            posting_date=sale_date,
            description=f"COGS Delivery {do_no}",
            lines=[
                JournalLineInput(account_code="5100", debit_base=total_cogs),
                JournalLineInput(account_code="1310", credit_base=total_cogs),
            ],
            source_type="DELIVERY_ORDER",
            source_id=do.id,
        )
        do.journal_entry_id = do_je.id

        inv_no = await next_document_number(db, comp.id, "INV", prefix="INV", year=year)
        inv = SalesInvoice(
            company_id=comp.id,
            branch_id=hq_branch.id,
            doc_no=inv_no,
            invoice_type="TAX_INVOICE",
            sales_order_id=so.id,
            customer_id=cust.id,
            invoice_date=sale_date,
            due_date=pay_date,
            currency="USD",
            fx_rate_to_base=Decimal("1.00000000"),
            subtotal_txn=so_sub,
            tax_amount_txn=so_tax,
            total_amount_txn=so_tot,
            total_amount_base=so_tot,
            paid_amount_txn=ZERO_MONEY,
            balance_due_txn=so_tot,
            status="POSTED",
            created_by=accountant.id,
            updated_by=finance.id,
            lines=[
                SalesInvoiceLine(
                    company_id=comp.id,
                    product_id=sol.product_id,
                    qty=sol.qty_ordered,
                    unit_price_txn=sol.unit_price_txn,
                    tax_rate_pct=Decimal("10.000"),
                    tax_amount_txn=round_money(sol.qty_ordered * sol.unit_price_txn * Decimal("0.10")),
                    line_total_txn=sol.line_total_txn,
                    created_by=accountant.id,
                    updated_by=accountant.id,
                )
                for sol in so.lines
            ],
        )
        db.add(inv)
        await db.flush()
        inv_je = await post_journal_entry(
            db,
            company_id=comp.id,
            branch_id=hq_branch.id,
            actor_id=finance.id,
            posting_date=sale_date,
            description=f"Tax Invoice {inv_no}",
            lines=[
                JournalLineInput(account_code="1210", debit_base=so_tot, partner_type="CUSTOMER", partner_id=cust.id),
                JournalLineInput(account_code="4100", credit_base=so_sub),
                JournalLineInput(account_code="2210", credit_base=so_tax),
            ],
            source_type="SALES_INVOICE",
            source_id=inv.id,
        )
        inv.journal_entry_id = inv_je.id
        if (not is_current_year) or m <= 10:
            await record_ar_ap_payment(
                db,
                company_id=comp.id,
                branch_id=hq_branch.id,
                actor_id=finance.id,
                payment_type="RECEIPT",
                partner_type="CUSTOMER",
                partner_id=cust.id,
                bank_account_id=aba_bank.id,
                payment_date=pay_date,
                currency="USD",
                fx_rate_to_base=Decimal("1.00000000"),
                amount_txn=so_tot,
                allocations=[{"target_id": inv.id, "allocated_txn": so_tot}],
            )
        elif m == 11:
            half = round_money(so_tot / Decimal("2"))
            await record_ar_ap_payment(
                db,
                company_id=comp.id,
                branch_id=hq_branch.id,
                actor_id=finance.id,
                payment_type="RECEIPT",
                partner_type="CUSTOMER",
                partner_id=cust.id,
                bank_account_id=aba_bank.id,
                payment_date=pay_date,
                currency="USD",
                fx_rate_to_base=Decimal("1.00000000"),
                amount_txn=half,
                allocations=[{"target_id": inv.id, "allocated_txn": half}],
            )

        # --- C. RETAIL POS SHIFT & CHECKOUT ---
        shf_no = await next_document_number(db, comp.id, "POS-SHF", prefix="SHF", year=year)
        shift = PosShift(
            company_id=comp.id,
            branch_id=hq_branch.id,
            shift_no=shf_no,
            terminal_id=terminal.id,
            cashier_id=cashier.id,
            opened_at=datetime(year, m, 20, 8, 0, tzinfo=timezone.utc),
            closed_at=datetime(year, m, 20, 20, 0, tzinfo=timezone.utc),
            opening_float_usd=Decimal("100.0000"),
            opening_float_khr=Decimal("200000.00"),
            status="CLOSED",
            created_by=cashier.id,
            updated_by=cashier.id,
        )
        db.add(shift)
        await db.flush()

        pos_no = await next_document_number(db, comp.id, "POS", prefix="POS", year=year)
        pos_items = [(scn, Decimal(q["pos_scn"])), (rolls, Decimal(q["pos_rol"]))]
        pos_sub = ZERO_MONEY
        pos_tax = ZERO_MONEY
        pos_cogs = ZERO_MONEY
        pos_order = PosOrder(
            company_id=comp.id,
            branch_id=hq_branch.id,
            doc_no=pos_no,
            client_uuid=uuid.uuid5(comp.id, f"pos-{year}-{m}"),
            shift_id=shift.id,
            fx_rate_usd_khr=Decimal("4050.00000000"),
            subtotal_usd=ZERO_MONEY,
            tax_usd=ZERO_MONEY,
            total_usd=ZERO_MONEY,
            total_khr=Decimal("0.00"),
            status="POSTED",
            created_by=cashier.id,
            updated_by=cashier.id,
        )
        db.add(pos_order)
        await db.flush()
        for prod, qty in pos_items:
            net = round_money(qty * prod.sales_price)
            tax = round_money(net * Decimal("0.10"))
            pos_sub = round_money(pos_sub + net)
            pos_tax = round_money(pos_tax + tax)
            cogs = await issue_stock(
                db,
                company_id=comp.id,
                branch_id=hq_branch.id,
                warehouse_id=wh_main.id,
                product_id=prod.id,
                actor_id=cashier.id,
                qty=qty,
                txn_type="POS_OUT",
                doc_type="POS_ORDER",
                doc_id=pos_order.id,
                doc_no=pos_no,
            )
            pos_cogs = round_money(pos_cogs + cogs)
            db.add(
                PosOrderLine(
                    company_id=comp.id,
                    pos_order_id=pos_order.id,
                    product_id=prod.id,
                    qty=qty,
                    unit_price_usd=prod.sales_price,
                    tax_amount_usd=tax,
                    line_total_usd=round_money(net + tax),
                    cogs_base=cogs,
                    created_by=cashier.id,
                    updated_by=cashier.id,
                )
            )
        pos_tot = round_money(pos_sub + pos_tax)
        pos_khqr = round_money(pos_tot / Decimal("2"))
        pos_cash = round_money(pos_tot - pos_khqr)
        pos_order.subtotal_usd = pos_sub
        pos_order.tax_usd = pos_tax
        pos_order.total_usd = pos_tot
        pos_order.total_khr = round_khr_cash(pos_tot * Decimal("4050"))
        pos_order.paid_usd = pos_cash
        pos_order.paid_khqr_usd = pos_khqr
        shift.expected_cash_usd = round_money(Decimal("100.0000") + pos_cash)
        shift.counted_cash_usd = shift.expected_cash_usd

        pos_je = await post_journal_entry(
            db,
            company_id=comp.id,
            branch_id=hq_branch.id,
            actor_id=cashier.id,
            posting_date=pos_date,
            description=f"POS Daily Summary {pos_no}",
            lines=[
                JournalLineInput(account_code="1110", debit_base=pos_cash),
                JournalLineInput(account_code="1120", debit_base=pos_khqr),
                JournalLineInput(account_code="4100", credit_base=pos_sub),
                JournalLineInput(account_code="2210", credit_base=pos_tax),
                JournalLineInput(account_code="5100", debit_base=pos_cogs),
                JournalLineInput(account_code="1310", credit_base=pos_cogs),
            ],
            source_type="POS_ORDER",
            source_id=pos_order.id,
        )
        pos_order.journal_entry_id = pos_je.id

        # --- D. MONTHLY OPERATING EXPENSES & DEPRECIATION ---
        exp_amt = round_money(Decimal(q["exp_base"]) + Decimal(m * 15))
        exp_no = await next_document_number(db, comp.id, "EXP", prefix="EXP", year=year)
        post_exp_and_pay = (not is_current_year) or m <= 11
        claim = ExpClaim(
            company_id=comp.id,
            branch_id=hq_branch.id,
            doc_no=exp_no,
            cost_center_id=cc_hq.id,
            expense_account_id=rent_acct.id,
            claim_date=exp_date,
            category="Office Rent & Utilities",
            description=f"Monthly HQ Rent & Utilities ({year}-{m:02d})",
            currency="USD",
            amount_txn=exp_amt,
            total_base=exp_amt,
            status="POSTED" if post_exp_and_pay else "PENDING_APPROVAL",
            created_by=accountant.id,
            updated_by=finance.id,
        )
        db.add(claim)
        await db.flush()
        if post_exp_and_pay:
            claim.approved_by = finance.id
            budget.actual_amount_base = round_money(budget.actual_amount_base + exp_amt)
            exp_je = await post_journal_entry(
                db,
                company_id=comp.id,
                branch_id=hq_branch.id,
                actor_id=finance.id,
                posting_date=exp_date,
                description=f"Operating Expense {exp_no}",
                lines=[
                    JournalLineInput(account_code="6210", debit_base=exp_amt, cost_center_id=cc_hq.id),
                    JournalLineInput(account_code="1120", credit_base=exp_amt),
                ],
                source_type="EXPENSE_CLAIM",
                source_id=claim.id,
            )
            claim.journal_entry_id = exp_je.id

            fa1.accumulated_depr_base = round_money(fa1.accumulated_depr_base + Decimal("333.3333"))
            fa2.accumulated_depr_base = round_money(fa2.accumulated_depr_base + Decimal("166.6667"))
            await post_journal_entry(
                db,
                company_id=comp.id,
                branch_id=hq_branch.id,
                actor_id=finance.id,
                posting_date=pay_date,
                description=f"Monthly Fixed Asset Depreciation ({year}-{m:02d})",
                lines=[
                    JournalLineInput(account_code="6410", debit_base=Decimal("500.0000")),
                    JournalLineInput(account_code="1590", credit_base=Decimal("500.0000")),
                ],
                source_type="FA_DEPRECIATION",
                source_id=uuid.uuid5(comp.id, f"{year}-{m:02d}-depr"),
            )

        # --- E. MONTHLY CAMBODIA PAYROLL RUNS (ToS + NSSF) ---
        run_code = await next_document_number(db, comp.id, "PAYR", prefix="PAYR", year=year, monthly=True, month=m)
        run = PayRun(
            company_id=comp.id,
            branch_id=hq_branch.id,
            run_code=run_code,
            pay_year=year,
            pay_month=m,
            fx_rate_usd_khr=Decimal("4050.00000000"),
            status="POSTED" if post_exp_and_pay else "PENDING_APPROVAL",
            created_by=payroll_off.id,
            updated_by=finance.id,
        )
        db.add(run)
        await db.flush()
        tot_g = tot_ee = tot_er = tot_tos = tot_net = ZERO_MONEY
        for emp in all_emps:
            calc = compute_cambodia_payroll_line(
                basic_salary_usd=emp.base_salary_usd,
                allowances_usd=emp.default_allowance_usd,
                fx_rate_usd_khr=Decimal("4050"),
                is_resident=emp.is_resident,
                tax_dependents=emp.tax_dependents,
                nssf_wage_floor_khr=stat_cfg.nssf_wage_floor_khr if stat_cfg else Decimal("600000.00"),
                nssf_wage_ceiling_khr=stat_cfg.nssf_wage_ceiling_khr if stat_cfg else Decimal("1500000.00"),
            )
            db.add(
                PayPayslip(
                    company_id=comp.id,
                    payroll_run_id=run.id,
                    employee_id=emp.id,
                    basic_salary_usd=emp.base_salary_usd,
                    allowances_usd=emp.default_allowance_usd,
                    gross_khr=calc["gross_khr"],
                    nssf_contributory_khr=calc["nssf_contributory_khr"],
                    nssf_ee_khr=calc["nssf_ee_khr"],
                    nssf_er_khr=calc["nssf_er_khr"],
                    taxable_salary_khr=calc["taxable_salary_khr"],
                    tos_khr=calc["tos_khr"],
                    net_pay_khr=calc["net_pay_khr"],
                    net_pay_base=calc["net_pay_base"],
                    created_by=payroll_off.id,
                    updated_by=payroll_off.id,
                )
            )
            tot_g = round_money(tot_g + calc["gross_usd"])
            tot_ee = round_money(tot_ee + calc["nssf_ee_base"])
            tot_er = round_money(tot_er + calc["nssf_er_base"])
            tot_tos = round_money(tot_tos + calc["tos_base"])
            tot_net = round_money(tot_net + calc["net_pay_base"])
        run.total_gross_base = tot_g
        run.total_nssf_ee_base = tot_ee
        run.total_nssf_er_base = tot_er
        run.total_tos_base = tot_tos
        run.total_net_base = tot_net
        if post_exp_and_pay:
            run.approved_by = finance.id
            tot_nssf_pay = round_money(tot_ee + tot_er)
            sal_pay = round_money((tot_g + tot_er) - tot_tos - tot_nssf_pay)
            pay_je = await post_journal_entry(
                db,
                company_id=comp.id,
                branch_id=hq_branch.id,
                actor_id=finance.id,
                posting_date=pay_date,
                description=f"Payroll Posting {run_code}",
                lines=[
                    JournalLineInput(account_code="6110", debit_base=tot_g),
                    JournalLineInput(account_code="6120", debit_base=tot_er),
                    JournalLineInput(account_code="2151", credit_base=sal_pay),
                    JournalLineInput(account_code="2152", credit_base=tot_tos),
                    JournalLineInput(account_code="2153", credit_base=tot_nssf_pay),
                ],
                source_type="PAYROLL_RUN",
                source_id=run.id,
            )
            run.journal_entry_id = pay_je.id

    periods = (
        await db.execute(select(AccFiscalPeriod).where(AccFiscalPeriod.company_id == comp.id, AccFiscalPeriod.fiscal_year == year))
    ).scalars().all()
    for p in periods:
        if (not is_current_year) or p.period_number <= 10:
            p.status = "SOFT_CLOSED"

    if is_current_year:
        db.add(
            AprInstance(
                company_id=comp.id,
                branch_id=hq_branch.id,
                document_type="EXPENSE_CLAIM",
                document_id=uuid.uuid4(),
                document_no="EXP-2026-00012",
                amount_base=Decimal("1630.0000"),
                required_role_code="FINANCE_MANAGER",
                submitted_by=accountant.id,
                status="PENDING_APPROVAL",
                created_by=accountant.id,
                updated_by=accountant.id,
            )
        )
        db.add(
            AprInstance(
                company_id=comp.id,
                branch_id=hq_branch.id,
                document_type="PAYROLL_RUN",
                document_id=uuid.uuid4(),
                document_no="PAYR-2026-12",
                amount_base=Decimal("4660.0000"),
                required_role_code="FINANCE_MANAGER",
                submitted_by=payroll_off.id,
                status="PENDING_APPROVAL",
                created_by=payroll_off.id,
                updated_by=payroll_off.id,
            )
        )

    db.add(
        SysSetting(
            company_id=comp.id,
            setting_key=f"year_{year}_seeded",
            setting_value={"seeded_at": datetime.now(timezone.utc).isoformat(), "months": 12},
            description=f"1-Year {year} SME-ERP transactional dataset",
        )
    )
    return True


async def seed_multi_year_data(db: AsyncSession, years: Iterable[int] = (2024, 2025, 2026)) -> dict:
    await seed_initial_data(db)
    ctx = await _ensure_master_context(db)
    comp = ctx["comp"]

    seeded_now: list[int] = []
    skipped: list[int] = []
    for yr in years:
        did_seed = await _seed_single_year(db, ctx, yr)
        if did_seed:
            seeded_now.append(yr)
        else:
            skipped.append(yr)

    await db.commit()
    await redis_manager.delete_pattern(f"dash:{comp.id}:*")
    return {
        "status": "seeded_multi_year" if seeded_now else "already_seeded",
        "seeded_years": seeded_now,
        "skipped_years": skipped,
        "company_id": str(comp.id),
    }


async def seed_one_year_data(db: AsyncSession) -> dict:
    return await seed_multi_year_data(db, years=(2026,))


async def main() -> None:
    async with AsyncSessionLocal() as db:
        result = await seed_multi_year_data(db, years=(2024, 2025, 2026))
        print("Seed result:", result)


if __name__ == "__main__":
    asyncio.run(main())
