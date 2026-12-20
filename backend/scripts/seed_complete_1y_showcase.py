"""Populate a comprehensive 1-year (2026 Jan-Dec) ERP showcase dataset across all SRS modules.

Fills every operational, CRM, sales, purchasing, warehouse, manufacturing, projects,
fixed assets, HR/payroll, banking, tax, approvals, and admin screen so users can
inspect and test all UI workflows end-to-end while keeping Trial Balance strictly balanced.

Usage inside container:
    python scripts/seed_complete_1y_showcase.py
"""

import asyncio
import calendar
import sys
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

_ROOT = str(Path(__file__).resolve().parent.parent)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from sqlalchemy import func, select

from app.core.decimal_utils import round_money
from app.core.redis_client import redis_manager
from app.db.base import DEFAULT_TENANT_ID
from app.db.session import AsyncSessionLocal
from app.modules.accounting.models import (
    AccAccount,
    AccBankAccount,
    AccCambodiaTaxFiling,
    AccFiscalPeriod,
    AccFxRevaluationRun,
    AccJournalEntry,
    AccJournalLine,
    AccTaxLedgerEntry,
    ArCollectionActivity,
    ArCustomerRefund,
    CashClosing,
)
from app.modules.admin.models import (
    SysBackupRun,
    SysImportJob,
    SysIntegrationEndpoint,
    SysIntegrationLog,
    SysSetting,
)
from app.modules.approvals.models import AprDelegation, AprInstance, AprRule, AprWorkflow, AprWorkflowStep
from app.modules.auth.models import AuthUser
from app.modules.crm.models import (
    CrmActivity,
    CrmCustomer,
    CrmCustomerGroup,
    CrmLead,
    CrmLoyaltyProgram,
    CrmLoyaltyTransaction,
    CrmOpportunity,
    CrmPartyAddress,
)
from app.modules.docs_notify.models import DmsDocument, DmsTemplate, DocChatterMessage
from app.modules.expenses.models import ExpClaim
from app.modules.fixed_assets.models import (
    FamAsset,
    FamAssetMaintenance,
    FamAssetTransaction,
    FamDepreciationSchedule,
)
from app.modules.hr.models import (
    HrAttendanceLog,
    HrEmployee,
    HrEmployeeDependent,
    HrEmploymentContract,
    HrHoliday,
    HrLeaveBalance,
    HrLeaveRequest,
    HrPerformanceReview,
    HrPosition,
)
from app.modules.inventory.models import (
    InvStockAdjustment,
    InvStockCount,
    InvStockCountLine,
    InvStockReservation,
    WmsBin,
    WmsPackage,
    WmsPickList,
    WmsPickListLine,
    WmsPutawayTask,
    WmsQualityInspection,
    WmsStockTransfer,
    WmsWarehouse,
)
from app.modules.manufacturing.models import MfgBom, MfgWorkOrder
from app.modules.mdm.models import (
    MdmBrand,
    MdmCategory,
    MdmExchangeRate,
    MdmPaymentMethod,
    MdmPriceList,
    MdmPriceListItem,
    MdmProduct,
    MdmTax,
    MdmUom,
    MdmUomConversion,
)
from app.modules.org.models import OrgBranch, OrgCompany, OrgCostCenter, OrgDepartment
from app.modules.payroll.models import PayLoan, PayPayslip, PayPayslipLine, PayRun
from app.modules.pos.models import PosOrder, PosShift
from app.modules.projects.models import PrjProject, PrjTimesheet
from app.modules.purchasing.models import (
    PurGoodsReceipt,
    PurLandedCostAllocation,
    PurLandedCostVoucher,
    PurOrder,
    PurRequisition,
    PurReturn,
    PurReturnLine,
    PurRfq,
    PurRfqLine,
    PurRfqResponse,
    PurSupplier,
    PurSupplierBill,
    PurThreeWayMatchResult,
)
from app.modules.sales.models import (
    SalesInvoice,
    SalesOrder,
    SalesQuotation,
    SalesQuotationLine,
    SalesReturn,
    SalesReturnLine,
)
from app.modules.srs_models import (
    AccFiscalYear,
    ApDebitNote,
    ApLedgerEntry,
    ArCreditNote,
    ArCreditNoteLine,
    ArLedgerEntry,
    CrmCustomerContact,
    CshBankStatementImport,
    CshFundTransfer,
    FamAssetCategory,
    HrOvertimeRequest,
    InvSerialNumber,
    InvStockAdjustmentLine,
    InvStockTransferLine,
    MdmPaymentTerm,
    MdmProductBarcode,
    MdmTaxRate,
    MfgProductionPlan,
    MfgWorkOrderMaterial,
    MfgWorkOrderOperation,
    MfgWorkCenter,
    PaySalaryStructure,
    PosCashMovement,
    PosKhqrTransaction,
    PrjBillingSchedule,
    PrjBudgetLine,
    PrjMilestone,
    PrjServiceContract,
    PrjTask,
    PurRequestLine,
    PurSupplierContact,
)


async def seed_complete_1y_showcase(year: int = 2026, force: bool = False) -> dict:
    async with AsyncSessionLocal() as db:
        comp = (await db.execute(select(OrgCompany).where(OrgCompany.code == "ICT-BMC"))).scalar_one_or_none()
        if not comp:
            comp = (await db.execute(select(OrgCompany).limit(1))).scalar_one()
        cid = comp.id
        tid = DEFAULT_TENANT_ID

        marker = (
            await db.execute(
                select(SysSetting).where(
                    SysSetting.company_id == cid,
                    SysSetting.setting_key == f"complete_1y_showcase_{year}",
                )
            )
        ).scalar_one_or_none()
        if marker and not force:
            return {"status": "already_seeded", "year": year}

        hq_branch = (
            await db.execute(select(OrgBranch).where(OrgBranch.company_id == cid).order_by(OrgBranch.code))
        ).scalars().first()
        sr_branch = (
            await db.execute(select(OrgBranch).where(OrgBranch.company_id == cid, OrgBranch.code == "SR-BR"))
        ).scalar_one_or_none() or hq_branch
        bid = hq_branch.id

        admin = (
            await db.execute(select(AuthUser).where(AuthUser.company_id == cid, AuthUser.username == "admin"))
        ).scalar_one_or_none() or (await db.execute(select(AuthUser).where(AuthUser.company_id == cid))).scalars().first()
        finance = (
            await db.execute(select(AuthUser).where(AuthUser.company_id == cid, AuthUser.username == "finance"))
        ).scalar_one_or_none() or admin
        accountant = (
            await db.execute(select(AuthUser).where(AuthUser.company_id == cid, AuthUser.username == "accountant"))
        ).scalar_one_or_none() or admin
        cashier = (
            await db.execute(select(AuthUser).where(AuthUser.company_id == cid, AuthUser.username == "cashier"))
        ).scalar_one_or_none() or admin

        accts = {
            a.code: a for a in (await db.execute(select(AccAccount).where(AccAccount.company_id == cid))).scalars().all()
        }
        banks = (await db.execute(select(AccBankAccount).where(AccBankAccount.company_id == cid))).scalars().all()
        aba_bank = next((b for b in banks if b.code == "ABA-USD"), banks[0])
        cash_bank = next((b for b in banks if b.code == "CASH-USD"), banks[-1])
        cc_hq = (await db.execute(select(OrgCostCenter).where(OrgCostCenter.company_id == cid))).scalars().first()

        warehouses = (await db.execute(select(WmsWarehouse).where(WmsWarehouse.company_id == cid))).scalars().all()
        wh_main = next((w for w in warehouses if w.code == "WH-MAIN"), warehouses[0])
        wh_sr = next((w for w in warehouses if w.code == "WH-SR"), warehouses[-1])

        uoms = (await db.execute(select(MdmUom).where(MdmUom.company_id == cid))).scalars().all()
        uom_pcs = next((u for u in uoms if u.code == "PCS"), uoms[0])
        taxes = (await db.execute(select(MdmTax).where(MdmTax.company_id == cid))).scalars().all()
        vat_tax = taxes[0] if taxes else None

        products = (await db.execute(select(MdmProduct).where(MdmProduct.company_id == cid).order_by(MdmProduct.sku))).scalars().all()
        customers = (await db.execute(select(CrmCustomer).where(CrmCustomer.company_id == cid).order_by(CrmCustomer.customer_code))).scalars().all()
        suppliers = (await db.execute(select(PurSupplier).where(PurSupplier.company_id == cid).order_by(PurSupplier.supplier_code))).scalars().all()
        employees = (await db.execute(select(HrEmployee).where(HrEmployee.company_id == cid).order_by(HrEmployee.emp_code))).scalars().all()
        leads = (await db.execute(select(CrmLead).where(CrmLead.company_id == cid))).scalars().all()
        projects = (await db.execute(select(PrjProject).where(PrjProject.company_id == cid))).scalars().all()
        assets = (await db.execute(select(FamAsset).where(FamAsset.company_id == cid).order_by(FamAsset.asset_code))).scalars().all()
        boms = (await db.execute(select(MfgBom).where(MfgBom.company_id == cid))).scalars().all()
        work_orders = (await db.execute(select(MfgWorkOrder).where(MfgWorkOrder.company_id == cid))).scalars().all()
        sales_orders = (await db.execute(select(SalesOrder).where(SalesOrder.company_id == cid).order_by(SalesOrder.order_date))).scalars().all()
        sales_invoices = (await db.execute(select(SalesInvoice).where(SalesInvoice.company_id == cid).order_by(SalesInvoice.invoice_date))).scalars().all()
        pur_orders = (await db.execute(select(PurOrder).where(PurOrder.company_id == cid).order_by(PurOrder.order_date))).scalars().all()
        grns = (await db.execute(select(PurGoodsReceipt).where(PurGoodsReceipt.company_id == cid).order_by(PurGoodsReceipt.receipt_date))).scalars().all()
        bills = (await db.execute(select(PurSupplierBill).where(PurSupplierBill.company_id == cid).order_by(PurSupplierBill.bill_date))).scalars().all()
        exp_claims = (await db.execute(select(ExpClaim).where(ExpClaim.company_id == cid).order_by(ExpClaim.claim_date))).scalars().all()
        payslips = (await db.execute(select(PayPayslip).where(PayPayslip.company_id == cid))).scalars().all()
        shifts = (await db.execute(select(PosShift).where(PosShift.company_id == cid))).scalars().all()
        pos_orders = (await db.execute(select(PosOrder).where(PosOrder.company_id == cid))).scalars().all()
        periods = {
            p.period_code: p
            for p in (await db.execute(select(AccFiscalPeriod).where(AccFiscalPeriod.company_id == cid))).scalars().all()
        }

        counts: dict[str, int] = {}

        def _add(key: str, obj: object) -> None:
            db.add(obj)
            counts[key] = counts.get(key, 0) + 1

        # ── 1. Master Data & Fiscal Years ───────────────────────────────────────────
        if not (await db.execute(select(AccFiscalYear.id).where(AccFiscalYear.company_id == cid).limit(1))).scalar_one_or_none():
            for yr in (2024, 2025, 2026):
                _add(
                    "fiscal_years",
                    AccFiscalYear(
                        company_id=cid,
                        tenant_id=tid,
                        branch_id=bid,
                        code=f"FY{yr}",
                        start_date=date(yr, 1, 1),
                        end_date=date(yr, 12, 31),
                        status="CLOSED" if yr < 2026 else "OPEN",
                    ),
                )

        if not (await db.execute(select(MdmUom.id).where(MdmUom.company_id == cid, MdmUom.code == "BOX").limit(1))).scalar_one_or_none():
            uom_box = MdmUom(company_id=cid, tenant_id=tid, branch_id=bid, code="BOX", name_en="Box (12 pcs)", name_km="ប្រអប់ (១២)")
            uom_ctn = MdmUom(company_id=cid, tenant_id=tid, branch_id=bid, code="CTN", name_en="Carton (50 rolls)", name_km="កេស (៥០)")
            db.add_all([uom_box, uom_ctn])
            await db.flush()
            _add("mdm_uom_conversions", MdmUomConversion(company_id=cid, tenant_id=tid, branch_id=bid, from_uom_id=uom_box.id, to_uom_id=uom_pcs.id, factor=Decimal("12.000000")))
            _add("mdm_uom_conversions", MdmUomConversion(company_id=cid, tenant_id=tid, branch_id=bid, from_uom_id=uom_ctn.id, to_uom_id=uom_pcs.id, factor=Decimal("50.000000")))

        if not (await db.execute(select(MdmBrand.id).where(MdmBrand.company_id == cid).limit(1))).scalar_one_or_none():
            for code, bname in [("DELL", "Dell Enterprise"), ("EPSON", "Epson Asia"), ("ZEBRA", "Zebra Auto-ID"), ("MIKROTIK", "MikroTik Networking")]:
                _add("mdm_brands", MdmBrand(company_id=cid, tenant_id=tid, branch_id=bid, code=code, name_en=bname, name_km=bname))

        if not (await db.execute(select(MdmCategory.id).where(MdmCategory.company_id == cid).limit(1))).scalar_one_or_none():
            inv_id = accts["1310"].id
            cogs_id = accts["5100"].id
            rev_id = accts["4100"].id
            for code, cname, km in [
                ("HW-POS", "POS & Retail Hardware", "ឧបករណ៍លក់ POS"),
                ("HW-COMP", "Commercial Computers", "កុំព្យូទ័រអាជីវកម្ម"),
                ("CONS", "Thermal Paper & Consumables", "ក្រដាស និងសម្ភារៈប្រើប្រាស់"),
            ]:
                _add("mdm_categories", MdmCategory(company_id=cid, tenant_id=tid, branch_id=bid, code=code, name_en=cname, name_km=km, inv_account_id=inv_id, cogs_account_id=cogs_id, rev_account_id=rev_id))

        if not (await db.execute(select(MdmExchangeRate.id).where(MdmExchangeRate.company_id == cid).limit(1))).scalar_one_or_none():
            for m in range(1, 13):
                khr = Decimal(4060 + (m * 4))
                _add(
                    "mdm_exchange_rates",
                    MdmExchangeRate(
                        company_id=cid,
                        tenant_id=tid,
                        branch_id=bid,
                        from_currency="USD",
                        to_currency="KHR",
                        rate_to_base=khr,
                        rate_type="NBC_OFFICIAL",
                        effective_date=date(year, m, 1),
                        is_referenced=True,
                    ),
                )

        if not (await db.execute(select(MdmPriceList.id).where(MdmPriceList.company_id == cid).limit(1))).scalar_one_or_none():
            pl_vip = MdmPriceList(company_id=cid, tenant_id=tid, branch_id=bid, name_en="VIP Corporate (-8%)", name_km="តម្លៃអតិថិជន VIP (-8%)", currency="USD", customer_tier="VIP", valid_from=date(year, 1, 1), valid_to=date(year, 12, 31))
            pl_whs = MdmPriceList(company_id=cid, tenant_id=tid, branch_id=bid, name_en="Cambodia Wholesale (-15%)", name_km="តម្លៃលក់ដុំ (-15%)", currency="USD", customer_tier="WHOLESALE", valid_from=date(year, 1, 1), valid_to=date(year, 12, 31))
            db.add_all([pl_vip, pl_whs])
            await db.flush()
            for prod in products:
                _add("mdm_price_list_items", MdmPriceListItem(company_id=cid, tenant_id=tid, branch_id=bid, price_list_id=pl_vip.id, product_id=prod.id, min_qty=Decimal("1"), unit_price=round_money(prod.sales_price * Decimal("0.92"))))
                _add("mdm_price_list_items", MdmPriceListItem(company_id=cid, tenant_id=tid, branch_id=bid, price_list_id=pl_whs.id, product_id=prod.id, min_qty=Decimal("5"), unit_price=round_money(prod.sales_price * Decimal("0.85"))))

        if not (await db.execute(select(MdmPaymentMethod.id).where(MdmPaymentMethod.company_id == cid).limit(1))).scalar_one_or_none():
            for code, n_en, n_km, ccy, acct_code, khqr in [
                ("CASH_USD", "Cash USD", "សាច់ប្រាក់ដុល្លារ", "USD", "1110", False),
                ("CASH_KHR", "Cash KHR", "សាច់ប្រាក់រៀល", "KHR", "1125", False),
                ("ABA_BANK", "ABA Bank Transfer", "ផ្ទេរប្រាក់ ABA", "USD", "1120", False),
                ("KHQR_NBC", "Bakong KHQR", "បាគង KHQR", "USD", "1130", True),
            ]:
                _add("mdm_payment_methods", MdmPaymentMethod(company_id=cid, tenant_id=tid, branch_id=bid, code=code, name_en=n_en, name_km=n_km, currency=ccy, gl_account_id=accts[acct_code].id, is_khqr=khqr))

        if not (await db.execute(select(MdmPaymentTerm.id).where(MdmPaymentTerm.company_id == cid).limit(1))).scalar_one_or_none():
            for code, pname, days in [("CASH", "Due on Receipt", 0), ("NET15", "Net 15 Days", 15), ("NET30", "Net 30 Days", 30)]:
                _add("payment_terms", MdmPaymentTerm(company_id=cid, tenant_id=tid, branch_id=bid, code=code, name=pname, due_days=days))

        if not (await db.execute(select(MdmProductBarcode.id).where(MdmProductBarcode.company_id == cid).limit(1))).scalar_one_or_none():
            for prod in products:
                if prod.barcode:
                    _add("product_barcodes", MdmProductBarcode(company_id=cid, tenant_id=tid, branch_id=bid, product_id=prod.id, barcode=prod.barcode, uom_id=uom_pcs.id))

        if vat_tax and not (await db.execute(select(MdmTaxRate.id).where(MdmTaxRate.company_id == cid).limit(1))).scalar_one_or_none():
            _add("tax_rates", MdmTaxRate(company_id=cid, tenant_id=tid, branch_id=bid, tax_code_id=vat_tax.id, rate_percent=Decimal("10.00"), effective_from=date(2024, 1, 1), legal_reference="Cambodia GDT VAT Law Art. 64"))

        # ── 2. Organization Departments & Positions ─────────────────────────────────
        depts = (await db.execute(select(OrgDepartment).where(OrgDepartment.company_id == cid))).scalars().all()
        existing_dept_codes = {d.code for d in depts}
        for code, n_en, n_km in [
            ("DEPT-FIN", "Finance & Accounting", "ហិរញ្ញវត្ថុ និងគណនេយ្យ"),
            ("DEPT-SAL", "Sales & Enterprise CRM", "ផ្នែកលក់ និងអតិថិជន"),
            ("DEPT-WMS", "Warehouse & Supply Chain", "ឃ្លាំង និងផ្គត់ផ្គង់"),
            ("DEPT-HR", "Human Resources & Payroll", "ធនធានមនុស្ស"),
        ]:
            if code not in existing_dept_codes:
                d = OrgDepartment(company_id=cid, tenant_id=tid, branch_id=bid, code=code, name_en=n_en, name_km=n_km)
                db.add(d)
                depts.append(d)
        await db.flush()

        if not (await db.execute(select(HrPosition.id).where(HrPosition.company_id == cid).limit(1))).scalar_one_or_none():
            for code, t_en, t_km in [
                ("POS-FIN-MGR", "Finance Manager", "ប្រធានហិរញ្ញវត្ថុ"),
                ("POS-CSH-SNR", "Senior Cashier", "បេឡាករជាន់ខ្ពស់"),
                ("POS-WMS-SUP", "Warehouse Supervisor", "អ្នកគ្រប់គ្រងឃ្លាំង"),
                ("POS-SAL-EXE", "Sales Executive", "មន្ត្រីផ្នែកលក់"),
            ]:
                _add("positions", HrPosition(company_id=cid, tenant_id=tid, branch_id=bid, code=code, title_en=t_en, title_km=t_km, department_id=depts[0].id))

        # ── 3. CRM Groups, Contacts, Pipeline Opportunities, Activities, Loyalty ────
        if not (await db.execute(select(CrmCustomerGroup.id).where(CrmCustomerGroup.company_id == cid).limit(1))).scalar_one_or_none():
            for code, name_en, name_km, disc in [
                ("CORP", "Corporate Accounts", "អតិថិជនសាជីវកម្ម", Decimal("5.00")),
                ("RETAIL", "Supermarkets & Retail", "ផ្សារទំនើប និងលក់រាយ", Decimal("8.00")),
            ]:
                _add("customer_groups", CrmCustomerGroup(company_id=cid, tenant_id=tid, branch_id=bid, code=code, name_en=name_en, name_km=name_km, discount_pct=disc))

        if not (await db.execute(select(CrmCustomerContact.id).where(CrmCustomerContact.company_id == cid).limit(1))).scalar_one_or_none():
            for idx, c in enumerate(customers, start=1):
                _add("customer_contacts", CrmCustomerContact(company_id=cid, tenant_id=tid, branch_id=bid, customer_id=c.id, name=f"Purchasing Head {idx}", position="Procurement Director", phone=c.phone, email=f"buyer{idx}@partner.kh", is_primary=True))
                _add("crm_party_addresses", CrmPartyAddress(company_id=cid, tenant_id=tid, branch_id=bid, party_type="CUSTOMER", party_id=c.id, address_kind="BILLING", street=f"Street {200 + idx * 12}", sangkat="Tonle Bassac", khan="Chamkar Mon", province="Phnom Penh", is_default=True))

        if not (await db.execute(select(CrmOpportunity.id).where(CrmOpportunity.company_id == cid).limit(1))).scalar_one_or_none():
            opp_specs = [
                ("Phnom Penh Supermarket POS Upgrade (24 Terminals)", "QUALIFIED", Decimal("18500.00"), Decimal("40")),
                ("Aeon Mall Vendor Barcode Rollout", "QUALIFIED", Decimal("9600.00"), Decimal("35")),
                ("Siem Reap Logistics Handheld Scanners", "PROPOSAL", Decimal("12400.00"), Decimal("60")),
                ("Mekong Microfinance Branch Printers", "PROPOSAL", Decimal("15200.00"), Decimal("65")),
                ("Sihanoukville Port WMS Routers & APs", "NEGOTIATION", Decimal("22800.00"), Decimal("80")),
                ("Battambang Agro Co-op ERP Rollout", "NEGOTIATION", Decimal("14500.00"), Decimal("75")),
                ("Canadia Pharmacy Chain 12-Store POS", "WON", Decimal("34200.00"), Decimal("100")),
                ("Lucky Express Thermal Roll Supply 2026", "WON", Decimal("11800.00"), Decimal("100")),
                ("Kampot Resort WiFi Infrastructure", "LOST", Decimal("8900.00"), Decimal("0")),
            ]
            for idx, (title, stage, val, prob) in enumerate(opp_specs):
                _add(
                    "opportunities",
                    CrmOpportunity(
                        company_id=cid,
                        tenant_id=tid,
                        branch_id=bid,
                        lead_id=leads[idx % len(leads)].id if leads else None,
                        customer_id=customers[idx % len(customers)].id,
                        title=title,
                        stage=stage,
                        expected_revenue_base=val,
                        probability_pct=prob,
                    ),
                )

        if not (await db.execute(select(CrmActivity.id).where(CrmActivity.company_id == cid).limit(1))).scalar_one_or_none():
            for idx, c in enumerate(customers):
                _add("crm_activities", CrmActivity(company_id=cid, tenant_id=tid, branch_id=bid, entity_type="CUSTOMER", entity_id=c.id, activity_type="CALL" if idx % 2 == 0 else "MEETING", subject=f"2026 Q4 Contract & Credit Review — {c.name_en}", due_at=datetime(year, 12, 10 + idx, 9, 30, tzinfo=timezone.utc), completed=(idx < 2)))

        if not (await db.execute(select(CrmLoyaltyProgram.id).where(CrmLoyaltyProgram.company_id == cid).limit(1))).scalar_one_or_none():
            prog = CrmLoyaltyProgram(company_id=cid, tenant_id=tid, branch_id=bid, name="ICT BMC Partner Rewards 2026", points_per_usd=Decimal("1.0000"), redeem_rate_usd_per_point=Decimal("0.010000"))
            db.add(prog)
            await db.flush()
            for idx, c in enumerate(customers):
                _add("loyalty_transactions", CrmLoyaltyTransaction(company_id=cid, tenant_id=tid, branch_id=bid, program_id=prog.id, customer_id=c.id, points_delta=Decimal(1200 + idx * 450), source_doc_type="ANNUAL_TIER", source_doc_id=c.id))

        # ── 4. 12-Month Sales Quotations, Sales Returns, Credit Notes, AR Ledger ────
        if not (await db.execute(select(SalesQuotation.id).where(SalesQuotation.company_id == cid).limit(1))).scalar_one_or_none():
            q_statuses = ["ACCEPTED", "ACCEPTED", "SENT", "ACCEPTED", "EXPIRED", "ACCEPTED", "ACCEPTED", "SENT", "ACCEPTED", "DRAFT", "ACCEPTED", "SENT"]
            for m in range(1, 13):
                prod = products[m % len(products)]
                qty = Decimal(4 + (m % 5))
                sub = round_money(qty * prod.sales_price)
                tax = round_money(sub * Decimal("0.10"))
                tot = round_money(sub + tax)
                q = SalesQuotation(
                    company_id=cid,
                    tenant_id=tid,
                    branch_id=bid,
                    doc_no=f"QT-{year}-{m:04d}",
                    customer_id=customers[m % len(customers)].id,
                    quote_date=date(year, m, 5),
                    valid_until=date(year, m, 25),
                    currency="USD",
                    fx_rate_to_base=Decimal("1.00000000"),
                    subtotal_txn=sub,
                    tax_txn=tax,
                    total_txn=tot,
                    total_base=tot,
                    status=q_statuses[m - 1],
                )
                db.add(q)
                await db.flush()
                _add("sales_quotations", SalesQuotationLine(company_id=cid, tenant_id=tid, branch_id=bid, quotation_id=q.id, product_id=prod.id, qty=qty, unit_price_txn=prod.sales_price, tax_rate_pct=Decimal("10.000"), line_total_txn=sub))

        if not (await db.execute(select(SalesReturn.id).where(SalesReturn.company_id == cid).limit(1))).scalar_one_or_none():
            for idx, m in enumerate((2, 4, 6, 8, 10, 12), start=1):
                prod = products[(m + 1) % len(products)]
                ret = SalesReturn(
                    company_id=cid,
                    tenant_id=tid,
                    branch_id=bid,
                    doc_no=f"SRET-{year}-{idx:04d}",
                    invoice_id=sales_invoices[idx % len(sales_invoices)].id if sales_invoices else None,
                    customer_id=customers[idx % len(customers)].id,
                    warehouse_id=wh_main.id,
                    return_date=date(year, m, 22),
                    reason="Packaging damaged in transit" if idx % 2 else "Wrong port specification swapped",
                    total_refund_txn=prod.sales_price,
                    status="POSTED" if m < 12 else "DRAFT",
                )
                db.add(ret)
                await db.flush()
                _add("sales_returns", SalesReturnLine(company_id=cid, tenant_id=tid, branch_id=bid, sales_return_id=ret.id, product_id=prod.id, qty_returned=Decimal("1.000000"), unit_price_txn=prod.sales_price, line_total_txn=prod.sales_price))

        if not (await db.execute(select(ArCreditNote.id).where(ArCreditNote.company_id == cid).limit(1))).scalar_one_or_none():
            for idx, m in enumerate((3, 6, 9, 11), start=1):
                inv = sales_invoices[idx % len(sales_invoices)] if sales_invoices else None
                cn = ArCreditNote(
                    company_id=cid,
                    tenant_id=tid,
                    branch_id=bid,
                    doc_no=f"CN-{year}-{idx:04d}",
                    doc_date=date(year, m, 24),
                    status="POSTED",
                    customer_id=customers[idx % len(customers)].id,
                    sales_invoice_id=inv.id if inv else None,
                    reason="Volume rebate & early settlement credit",
                    subtotal=Decimal("50.0000"),
                    tax_total=Decimal("5.0000"),
                    grand_total=Decimal("55.0000"),
                )
                db.add(cn)
                await db.flush()
                _add("credit_notes", ArCreditNoteLine(company_id=cid, tenant_id=tid, branch_id=bid, parent_id=cn.id, line_no=1, description="Contract quarterly rebate", quantity=Decimal("1"), unit_price=Decimal("50.0000"), line_net=Decimal("50.0000"), line_tax=Decimal("5.0000"), revenue_account_id=accts["4190"].id))

        if not (await db.execute(select(ArCustomerRefund.id).where(ArCustomerRefund.company_id == cid).limit(1))).scalar_one_or_none():
            _add("customer_refunds", ArCustomerRefund(company_id=cid, tenant_id=tid, branch_id=bid, doc_no=f"RFND-{year}-0001", customer_id=customers[0].id, bank_account_id=aba_bank.id, refund_date=date(year, 7, 15), amount_base=Decimal("55.0000"), status="POSTED"))
            for idx, inv in enumerate(sales_invoices[:4], start=1):
                _add("collection_activities", ArCollectionActivity(company_id=cid, tenant_id=tid, branch_id=bid, customer_id=inv.customer_id, invoice_id=inv.id, activity_date=inv.invoice_date + timedelta(days=20), channel="TELEGRAM", notes=f"Sent friendly payment reminder for {inv.doc_no}"))

        if not (await db.execute(select(ArLedgerEntry.id).where(ArLedgerEntry.company_id == cid).limit(1))).scalar_one_or_none():
            for inv in sales_invoices:
                if inv.invoice_date.year == year:
                    _add("ar_ledger_entries", ArLedgerEntry(company_id=cid, tenant_id=tid, branch_id=bid, customer_id=inv.customer_id, source_type="SALES_INVOICE", source_id=inv.id, doc_date=inv.invoice_date, due_date=inv.due_date, currency_code=inv.currency, amount=inv.total_amount_txn, amount_functional=inv.total_amount_base, open_amount=inv.balance_due_txn))

        # ── 5. 12-Month Purchasing: Requisitions, RFQs, Bids, Returns, LCVs, 3WM ────
        if not (await db.execute(select(PurSupplierContact.id).where(PurSupplierContact.company_id == cid).limit(1))).scalar_one_or_none():
            for idx, s in enumerate(suppliers, start=1):
                _add("supplier_contacts", PurSupplierContact(company_id=cid, tenant_id=tid, branch_id=bid, supplier_id=s.id, name=f"Vendor Account Rep {idx}", phone=s.phone, email=f"sales@supplier{idx}.kh", is_primary=True))

        if not (await db.execute(select(PurRequisition.id).where(PurRequisition.company_id == cid).limit(1))).scalar_one_or_none():
            for m in range(1, 13):
                prod = products[m % len(products)]
                pr = PurRequisition(
                    company_id=cid,
                    tenant_id=tid,
                    branch_id=bid,
                    doc_no=f"PR-{year}-{m:04d}",
                    department_id=depts[min(2, len(depts) - 1)].id,
                    cost_center_id=cc_hq.id if cc_hq else None,
                    req_date=date(year, m, 2),
                    estimated_total_base=round_money(prod.standard_cost * Decimal("10")),
                    notes=f"Monthly warehouse replenishment {year}-{m:02d}",
                    status="CONVERTED" if m < 12 else "APPROVED",
                )
                db.add(pr)
                await db.flush()
                _add("pur_requisitions", PurRequestLine(company_id=cid, tenant_id=tid, branch_id=bid, parent_id=pr.id, line_no=1, product_id=prod.id, description=prod.name_en, uom_id=uom_pcs.id, quantity=Decimal("10.0000"), estimated_unit_cost=prod.standard_cost, qty_ordered=Decimal("10.0000" if m < 12 else "0.0000")))

        if not (await db.execute(select(PurRfq.id).where(PurRfq.company_id == cid).limit(1))).scalar_one_or_none():
            for idx, m in enumerate((1, 3, 5, 7, 9, 11), start=1):
                prod = products[idx % len(products)]
                rfq = PurRfq(
                    company_id=cid,
                    tenant_id=tid,
                    branch_id=bid,
                    doc_no=f"RFQ-{year}-{idx:04d}",
                    issue_date=date(year, m, 3),
                    closing_date=date(year, m, 10),
                    status="AWARDED" if idx < 6 else "OPEN",
                )
                db.add(rfq)
                await db.flush()
                _add("rfqs", PurRfqLine(company_id=cid, tenant_id=tid, branch_id=bid, rfq_id=rfq.id, product_id=prod.id, qty_requested=Decimal("20.000000")))
                for s_idx, sup in enumerate(suppliers):
                    quote_tot = round_money(prod.standard_cost * Decimal("20") * (Decimal("1.00") + Decimal(s_idx) * Decimal("0.04")))
                    _add("rfq_responses", PurRfqResponse(company_id=cid, tenant_id=tid, branch_id=bid, rfq_id=rfq.id, supplier_id=sup.id, quoted_total_base=quote_tot, lead_time_days=3 + s_idx * 2, is_selected=(s_idx == 0 and idx < 6)))

        if not (await db.execute(select(PurReturn.id).where(PurReturn.company_id == cid).limit(1))).scalar_one_or_none():
            for idx, m in enumerate((4, 8, 12), start=1):
                prod = products[idx % len(products)]
                pret = PurReturn(company_id=cid, tenant_id=tid, branch_id=bid, doc_no=f"PRET-{year}-{idx:04d}", supplier_id=suppliers[idx % len(suppliers)].id, grn_id=grns[idx % len(grns)].id if grns else None, return_date=date(year, m, 18), total_amount_base=prod.standard_cost, status="POSTED" if m < 12 else "DRAFT")
                db.add(pret)
                await db.flush()
                _add("purchase_returns", PurReturnLine(company_id=cid, tenant_id=tid, branch_id=bid, purchase_return_id=pret.id, product_id=prod.id, qty_returned=Decimal("1.000000"), unit_cost_base=prod.standard_cost))

        if grns and not (await db.execute(select(PurLandedCostVoucher.id).where(PurLandedCostVoucher.company_id == cid).limit(1))).scalar_one_or_none():
            for idx in range(min(4, len(grns))):
                lcv = PurLandedCostVoucher(company_id=cid, tenant_id=tid, branch_id=bid, doc_no=f"LCV-{year}-{idx+1:04d}", grn_id=grns[idx].id, allocation_method="BY_VALUE", total_landed_cost_base=Decimal("180.0000"), status="POSTED")
                db.add(lcv)
                await db.flush()
                _add("landed_cost_vouchers", PurLandedCostAllocation(company_id=cid, tenant_id=tid, branch_id=bid, voucher_id=lcv.id, product_id=products[idx % len(products)].id, allocated_cost_base=Decimal("180.0000")))

        if not (await db.execute(select(ApDebitNote.id).where(ApDebitNote.company_id == cid).limit(1))).scalar_one_or_none():
            for idx, m in enumerate((5, 10), start=1):
                _add("debit_notes", ApDebitNote(company_id=cid, tenant_id=tid, branch_id=bid, doc_no=f"DN-{year}-{idx:04d}", doc_date=date(year, m, 20), status="POSTED", supplier_id=suppliers[idx % len(suppliers)].id, reason="Supplier freight overcharge adjustment", subtotal=Decimal("45.0000"), tax_total=Decimal("4.5000"), grand_total=Decimal("49.5000")))

        if not (await db.execute(select(ApLedgerEntry.id).where(ApLedgerEntry.company_id == cid).limit(1))).scalar_one_or_none():
            for b in bills:
                if b.bill_date.year == year:
                    _add("ap_ledger_entries", ApLedgerEntry(company_id=cid, tenant_id=tid, branch_id=bid, supplier_id=b.supplier_id, source_type="SUPPLIER_BILL", source_id=b.id, doc_date=b.bill_date, due_date=b.due_date, currency_code=b.currency, amount=b.total_amount_txn, amount_functional=b.total_amount_base, open_amount=b.balance_due_txn))

        if not (await db.execute(select(PurThreeWayMatchResult.id).where(PurThreeWayMatchResult.company_id == cid).limit(1))).scalar_one_or_none():
            for idx, b in enumerate(bills[:12]):
                _add("three_way_match_results", PurThreeWayMatchResult(company_id=cid, tenant_id=tid, branch_id=bid, bill_id=b.id, po_id=b.purchase_order_id, grn_id=b.grn_id, qty_variance=Decimal("0"), price_variance_base=Decimal("0"), match_status="MATCHED"))

        # ── 6. 12-Month Warehouse & Inventory Operations ────────────────────────────
        bins = (await db.execute(select(WmsBin).where(WmsBin.company_id == cid))).scalars().all()
        existing_bin_codes = {b.code for b in bins}
        for code, wh_id, zone in [("A-01-01", wh_main.id, "STORAGE"), ("A-01-02", wh_main.id, "PICKING"), ("R-01-01", wh_main.id, "RECEIVING"), ("SR-A-01", wh_sr.id, "STORAGE")]:
            if code not in existing_bin_codes:
                bn = WmsBin(company_id=cid, tenant_id=tid, branch_id=bid, warehouse_id=wh_id, code=code, zone_type=zone, max_units=Decimal("500"))
                db.add(bn)
                bins.append(bn)
        await db.flush()

        if not (await db.execute(select(InvStockCount.id).where(InvStockCount.company_id == cid).limit(1))).scalar_one_or_none():
            for m in range(1, 13):
                prod = products[m % len(products)]
                sc = InvStockCount(company_id=cid, tenant_id=tid, branch_id=bid, doc_no=f"CNT-{year}-{m:04d}", warehouse_id=wh_main.id, count_date=date(year, m, 27), status="POSTED" if m < 12 else "DRAFT")
                db.add(sc)
                await db.flush()
                _add("stock_counts", InvStockCountLine(company_id=cid, tenant_id=tid, branch_id=bid, stock_count_id=sc.id, product_id=prod.id, system_qty=Decimal("25.000000"), counted_qty=Decimal("25.000000"), variance_qty=Decimal("0.000000")))

        if not (await db.execute(select(WmsStockTransfer.id).where(WmsStockTransfer.company_id == cid).limit(1))).scalar_one_or_none():
            for m in range(1, 13):
                prod = products[m % len(products)]
                tr = WmsStockTransfer(company_id=cid, tenant_id=tid, branch_id=bid, doc_no=f"TRF-{year}-{m:04d}", from_warehouse_id=wh_main.id, to_warehouse_id=wh_sr.id, product_id=prod.id, qty=Decimal("2.000000"), transferred_unit_cost=prod.standard_cost, status="RECEIVED" if m < 12 else "IN_TRANSIT")
                db.add(tr)
                await db.flush()
                _add("wms_stock_transfers", InvStockTransferLine(company_id=cid, tenant_id=tid, branch_id=bid, parent_id=tr.id, line_no=1, product_id=prod.id, uom_id=uom_pcs.id, qty_shipped=Decimal("2.0000"), qty_received=Decimal("2.0000" if m < 12 else "0.0000"), unit_cost=prod.standard_cost))

        if not (await db.execute(select(WmsPutawayTask.id).where(WmsPutawayTask.company_id == cid).limit(1))).scalar_one_or_none():
            for m in range(1, 13):
                _add("putaway_tasks", WmsPutawayTask(company_id=cid, tenant_id=tid, branch_id=bid, grn_id=grns[m % len(grns)].id if grns else None, warehouse_id=wh_main.id, bin_id=bins[0].id, product_id=products[m % len(products)].id, qty=Decimal("10.000000"), status="COMPLETED" if m < 12 else "PENDING"))

        if sales_orders and not (await db.execute(select(WmsPickList.id).where(WmsPickList.company_id == cid).limit(1))).scalar_one_or_none():
            for idx, so in enumerate(sales_orders[:12]):
                pl = WmsPickList(company_id=cid, tenant_id=tid, branch_id=bid, sales_order_id=so.id, warehouse_id=wh_main.id, status="PICKED" if idx < 11 else "OPEN")
                db.add(pl)
                await db.flush()
                _add("pick_lists", WmsPickListLine(company_id=cid, tenant_id=tid, branch_id=bid, pick_list_id=pl.id, product_id=products[idx % len(products)].id, bin_id=bins[min(1, len(bins) - 1)].id, qty_to_pick=Decimal("2.000000"), qty_picked=Decimal("2.000000" if idx < 11 else "0.000000")))

        if not (await db.execute(select(WmsPackage.id).where(WmsPackage.company_id == cid).limit(1))).scalar_one_or_none():
            for m in range(1, 13):
                _add("packages", WmsPackage(company_id=cid, tenant_id=tid, branch_id=bid, package_no=f"PKG-{year}-{m:04d}", weight_kg=Decimal("4.5000") + Decimal(m) * Decimal("0.25"), status="SHIPPED" if m < 12 else "PACKED"))

        if not (await db.execute(select(WmsQualityInspection.id).where(WmsQualityInspection.company_id == cid).limit(1))).scalar_one_or_none():
            for idx, grn in enumerate(grns[:12]):
                _add("quality_inspections", WmsQualityInspection(company_id=cid, tenant_id=tid, branch_id=bid, source_type="GRN", source_id=grn.id, product_id=products[idx % len(products)].id, qty_inspected=Decimal("10.000000"), qty_passed=Decimal("10.000000"), qty_failed=Decimal("0.000000"), status="PASSED"))

        if not (await db.execute(select(InvStockAdjustment.id).where(InvStockAdjustment.company_id == cid).limit(1))).scalar_one_or_none():
            for idx in range(1, 7):
                prod = products[idx % len(products)]
                adj = InvStockAdjustment(company_id=cid, tenant_id=tid, branch_id=bid, doc_no=f"ADJ-{year}-{idx:04d}", warehouse_id=wh_main.id, product_id=prod.id, qty_delta=Decimal("1.000000"), unit_cost_base=prod.standard_cost, reason_code="FOUND_SURPLUS", notes="Cycle count verification adjustment", status="POSTED")
                db.add(adj)
                await db.flush()
                _add("inv_stock_adjustments", InvStockAdjustmentLine(company_id=cid, tenant_id=tid, branch_id=bid, parent_id=adj.id, line_no=1, product_id=prod.id, bin_id=bins[0].id, qty_change=Decimal("1.0000"), unit_cost=prod.standard_cost, value_change=prod.standard_cost))

        if not (await db.execute(select(InvSerialNumber.id).where(InvSerialNumber.company_id == cid).limit(1))).scalar_one_or_none():
            for idx in range(1, 13):
                _add("serial_numbers", InvSerialNumber(company_id=cid, tenant_id=tid, branch_id=bid, product_id=products[0].id, serial_no=f"SN-LAP-{year}-{idx:05d}", status="IN_STOCK" if idx > 8 else "SOLD", warehouse_id=wh_main.id, warranty_until=date(year + 1, idx, 15)))

        if sales_orders and not (await db.execute(select(InvStockReservation.id).where(InvStockReservation.company_id == cid).limit(1))).scalar_one_or_none():
            for idx, so in enumerate(sales_orders[:4]):
                _add("inv_stock_reservations", InvStockReservation(company_id=cid, tenant_id=tid, branch_id=bid, warehouse_id=wh_main.id, product_id=products[idx % len(products)].id, source_type="SALES_ORDER", source_id=so.id, qty_reserved=Decimal("2.000000"), status="ACTIVE"))

        # ── 7. Manufacturing Work Centers, Production Plans & WO Ops ────────────────
        wcs = (await db.execute(select(MfgWorkCenter).where(MfgWorkCenter.company_id == cid))).scalars().all()
        if not wcs:
            wc1 = MfgWorkCenter(company_id=cid, tenant_id=tid, branch_id=bid, code="WC-ASM-01", name="POS Kit Assembly Line", capacity_hours_per_day=Decimal("8.00"), labour_rate_per_hour=Decimal("12.00"), overhead_rate_per_hour=Decimal("6.00"))
            wc2 = MfgWorkCenter(company_id=cid, tenant_id=tid, branch_id=bid, code="WC-QC-01", name="Burn-In & QC Bench", capacity_hours_per_day=Decimal("8.00"), labour_rate_per_hour=Decimal("10.00"), overhead_rate_per_hour=Decimal("4.00"))
            db.add_all([wc1, wc2])
            wcs = [wc1, wc2]
            await db.flush()

        if not (await db.execute(select(MfgProductionPlan.id).where(MfgProductionPlan.company_id == cid).limit(1))).scalar_one_or_none():
            for q in range(1, 5):
                _add("production_plans", MfgProductionPlan(company_id=cid, tenant_id=tid, branch_id=bid, doc_no=f"MRP-{year}-Q{q}", doc_date=date(year, (q - 1) * 3 + 1, 5), status="COMPLETED" if q < 4 else "CONFIRMED", horizon_start=date(year, (q - 1) * 3 + 1, 1), horizon_end=date(year, q * 3, calendar.monthrange(year, q * 3)[1]), notes=f"Q{q} {year} POS Terminal Assembly MRP"))

        if work_orders and not (await db.execute(select(MfgWorkOrderOperation.id).where(MfgWorkOrderOperation.company_id == cid).limit(1))).scalar_one_or_none():
            for wo in work_orders:
                _add("work_order_operations", MfgWorkOrderOperation(company_id=cid, tenant_id=tid, branch_id=bid, parent_id=wo.id, line_no=1, work_center_id=wcs[0].id, sequence=10, planned_minutes=90, actual_minutes=85, status="COMPLETED"))
                _add("work_order_materials", MfgWorkOrderMaterial(company_id=cid, tenant_id=tid, branch_id=bid, parent_id=wo.id, line_no=1, product_id=products[1].id, required_qty=wo.planned_qty, issued_qty=wo.completed_qty, unit_cost=products[1].standard_cost))

        # ── 8. Projects Gantt Tasks, Milestones, Budgets, Timesheets, Contracts ─────
        if projects and not (await db.execute(select(PrjTask.id).where(PrjTask.company_id == cid).limit(1))).scalar_one_or_none():
            task_stages = ["done", "done", "review", "in_progress", "todo"]
            for p_idx, prj in enumerate(projects):
                for t_idx in range(1, 5):
                    due_mo = min(12, max(1, (p_idx * 2 + t_idx) % 12 + 1))
                    _add(
                        "project_tasks",
                        PrjTask(
                            company_id=cid,
                            tenant_id=tid,
                            branch_id=bid,
                            project_id=prj.id,
                            name=f"Phase {t_idx}: {'Site Survey' if t_idx == 1 else 'Hardware Staging' if t_idx == 2 else 'POS Integration UAT' if t_idx == 3 else 'Staff Go-Live Handover'}",
                            assignee_employee_id=employees[(p_idx + t_idx) % len(employees)].id if employees else None,
                            planned_hours=Decimal(12 + t_idx * 4),
                            status=task_stages[(p_idx + t_idx) % len(task_stages)],
                            due_date=date(year, due_mo, 15 + t_idx * 3),
                        ),
                    )
                _add("project_milestones", PrjMilestone(company_id=cid, tenant_id=tid, branch_id=bid, project_id=prj.id, name="Go-Live Signoff (50%)", due_date=date(year, min(12, p_idx * 2 + 2), 28), billing_amount=Decimal("2500.00"), status="BILLED" if p_idx < 3 else "PLANNED"))
                _add("project_budget_lines", PrjBudgetLine(company_id=cid, tenant_id=tid, branch_id=bid, project_id=prj.id, cost_type="LABOR", account_id=accts["6110"].id, budget_amount=prj.budget_base))
                _add("billing_schedules", PrjBillingSchedule(company_id=cid, tenant_id=tid, branch_id=bid, source_type="PROJECT", source_id=prj.id, billing_date=date(year, min(12, p_idx * 2 + 2), 28), amount=Decimal("2500.00"), status="BILLED" if p_idx < 3 else "SCHEDULED"))

        if projects and employees and not (await db.execute(select(PrjTimesheet.id).where(PrjTimesheet.company_id == cid).limit(1))).scalar_one_or_none():
            for m in range(1, 13):
                _add("prj_timesheets", PrjTimesheet(company_id=cid, tenant_id=tid, branch_id=bid, project_id=projects[m % len(projects)].id, employee_id=employees[m % len(employees)].id, work_date=date(year, m, 14), hours=Decimal("8.00"), hourly_bill_rate_base=Decimal("45.0000"), is_billable=True, is_billed=(m <= 10), status="APPROVED"))

        if not (await db.execute(select(PrjServiceContract.id).where(PrjServiceContract.company_id == cid).limit(1))).scalar_one_or_none():
            for idx, c in enumerate(customers):
                _add("service_contracts", PrjServiceContract(company_id=cid, tenant_id=tid, branch_id=bid, doc_no=f"AMC-{year}-{idx+1:04d}", doc_date=date(year, 1, 10), status="ACTIVE", customer_id=c.id, project_id=projects[idx % len(projects)].id if projects else None, start_date=date(year, 1, 1), end_date=date(year, 12, 31), billing_frequency="MONTHLY", recurring_amount=Decimal("350.00"), next_billing_date=date(year, 12, 31), auto_renew=True, notes="24/7 POS & Network SLA Contract"))

        # ── 9. Fixed Assets Categories, Maintenance & 12-Month Depreciation ─────────
        if not (await db.execute(select(FamAssetCategory.id).where(FamAssetCategory.company_id == cid).limit(1))).scalar_one_or_none():
            _add("asset_categories", FamAssetCategory(company_id=cid, tenant_id=tid, branch_id=bid, code="VEH", name="Motor Vehicles", depreciation_method="STRAIGHT_LINE", useful_life_months=60, tax_depreciation_class="Class 3 (20%)", asset_account_id=accts["1520"].id, accum_depr_account_id=accts["1590"].id, depr_expense_account_id=accts["6410"].id))
            _add("asset_categories", FamAssetCategory(company_id=cid, tenant_id=tid, branch_id=bid, code="EQP", name="Warehouse Equipment", depreciation_method="STRAIGHT_LINE", useful_life_months=60, tax_depreciation_class="Class 2 (25%)", asset_account_id=accts["1520"].id, accum_depr_account_id=accts["1590"].id, depr_expense_account_id=accts["6410"].id))

        if assets and not (await db.execute(select(FamDepreciationSchedule.id).where(FamDepreciationSchedule.company_id == cid).limit(1))).scalar_one_or_none():
            for ast in assets:
                monthly = round_money((ast.acquisition_cost_base - ast.salvage_value_base) / Decimal(max(1, ast.useful_life_months)))
                for m in range(1, 13):
                    last_day = calendar.monthrange(year, m)[1]
                    accum = round_money(monthly * Decimal(24 + m))
                    nbv = max(ast.salvage_value_base, round_money(ast.acquisition_cost_base - accum))
                    _add("depreciation_schedules", FamDepreciationSchedule(company_id=cid, tenant_id=tid, branch_id=bid, asset_id=ast.id, period_date=date(year, m, last_day), depreciation_base=monthly, accumulated_base=accum, net_book_value_base=nbv, is_posted=(m <= 11)))
                _add("asset_transactions", FamAssetTransaction(company_id=cid, tenant_id=tid, branch_id=bid, asset_id=ast.id, txn_type="ACQUISITION", txn_date=ast.acquisition_date, amount_base=ast.acquisition_cost_base))

        if assets and not (await db.execute(select(FamAssetMaintenance.id).where(FamAssetMaintenance.company_id == cid).limit(1))).scalar_one_or_none():
            for idx, m in enumerate((2, 4, 6, 8, 10, 12), start=1):
                _add("asset_maintenance", FamAssetMaintenance(company_id=cid, tenant_id=tid, branch_id=bid, asset_id=assets[idx % len(assets)].id, maintenance_date=date(year, m, 15), description=f"Scheduled preventive maintenance check Q{(m+2)//3}", cost_base=Decimal("85.0000")))

        # ── 10. HR Holidays, Contracts, Attendance, Leave, Reviews & Payroll Details ─
        if not (await db.execute(select(HrHoliday.id).where(HrHoliday.company_id == cid).limit(1))).scalar_one_or_none():
            for h_dt, h_en, h_km in [
                (date(year, 1, 7), "Victory Over Genocide Day", "ទិវាជ័យជម្នះ ៧ មករា"),
                (date(year, 4, 14), "Khmer New Year (Day 1)", "ពិធីបុណ្យចូលឆ្នាំថ្មីប្រពៃណីជាតិ"),
                (date(year, 4, 15), "Khmer New Year (Day 2)", "ពិធីបុណ្យចូលឆ្នាំថ្មី (ថ្ងៃទី២)"),
                (date(year, 4, 16), "Khmer New Year (Day 3)", "ពិធីបុណ្យចូលឆ្នាំថ្មី (ថ្ងៃទី៣)"),
                (date(year, 5, 1), "International Labor Day", "ទិវាពលកម្មអន្តរជាតិ"),
                (date(year, 5, 14), "King's Birthday", "ព្រះរាជពិធីបុណ្យចម្រើនព្រះជន្ម"),
                (date(year, 9, 24), "Constitution Day", "ទិវារដ្ឋធម្មនុញ្ញ"),
                (date(year, 10, 10), "Pchum Ben Festival", "ពិធីបុណ្យភ្ជុំបិណ្ឌ"),
                (date(year, 11, 9), "Independence Day", "ទិវាបុណ្យឯករាជ្យជាតិ"),
                (date(year, 11, 24), "Water Festival (Bon Om Touk)", "ពិធីបុណ្យអុំទូក"),
            ]:
                _add("holidays", HrHoliday(company_id=cid, tenant_id=tid, branch_id=bid, holiday_date=h_dt, name_en=h_en, name_km=h_km))

        if employees and not (await db.execute(select(HrEmploymentContract.id).where(HrEmploymentContract.company_id == cid).limit(1))).scalar_one_or_none():
            for idx, emp in enumerate(employees):
                _add("employment_contracts", HrEmploymentContract(company_id=cid, tenant_id=tid, branch_id=bid, employee_id=emp.id, contract_type="UDC", start_date=emp.join_date, base_salary_base=emp.base_salary_usd, status="ACTIVE"))
                _add("leave_balances", HrLeaveBalance(company_id=cid, tenant_id=tid, branch_id=bid, employee_id=emp.id, leave_type="ANNUAL", leave_year=year, entitled_days=Decimal("18.0"), used_days=Decimal("3.0")))
                if emp.tax_dependents > 0:
                    _add("employee_dependents", HrEmployeeDependent(company_id=cid, tenant_id=tid, branch_id=bid, employee_id=emp.id, full_name=f"Dependent of {emp.full_name_en}", relationship="CHILD", is_tax_eligible=True))
                for rev_p, rating in ((f"{year}-H1", 5 if idx % 2 == 0 else 4), (f"{year}-H2", 5)):
                    _add("performance_reviews", HrPerformanceReview(company_id=cid, tenant_id=tid, branch_id=bid, employee_id=emp.id, review_period=rev_p, rating=rating, comments="Consistently hits Cambodia ERP SLA & accuracy KPIs."))

        if employees and not (await db.execute(select(HrAttendanceLog.id).where(HrAttendanceLog.company_id == cid).limit(1))).scalar_one_or_none():
            for m in range(1, 13):
                for day in (3, 10, 17, 24):
                    for e_idx, emp in enumerate(employees):
                        _add(
                            "hr_attendance_logs",
                            HrAttendanceLog(
                                company_id=cid,
                                tenant_id=tid,
                                branch_id=bid,
                                employee_id=emp.id,
                                work_date=date(year, m, day),
                                check_in=datetime(year, m, day, 8, 0, tzinfo=timezone.utc),
                                check_out=datetime(year, m, day, 17, 30 if e_idx % 2 == 0 else 0, tzinfo=timezone.utc),
                                overtime_hours=Decimal("0.50") if e_idx % 2 == 0 else Decimal("0.00"),
                                status="PRESENT",
                            ),
                        )

        if employees and not (await db.execute(select(HrLeaveRequest.id).where(HrLeaveRequest.company_id == cid).limit(1))).scalar_one_or_none():
            for m in range(1, 13):
                emp = employees[m % len(employees)]
                _add("hr_leave_requests", HrLeaveRequest(company_id=cid, tenant_id=tid, branch_id=bid, employee_id=emp.id, leave_type="ANNUAL" if m % 3 else "SICK", start_date=date(year, m, 20), end_date=date(year, m, 21), days_count=Decimal("2.0"), reason="Scheduled personal leave" if m % 3 else "Medical consultation", status="APPROVED" if m < 12 else "PENDING", approved_by=admin.id if m < 12 else None))

        if employees and not (await db.execute(select(HrOvertimeRequest.id).where(HrOvertimeRequest.company_id == cid).limit(1))).scalar_one_or_none():
            for idx, m in enumerate((4, 10, 11, 12), start=1):
                _add("overtime_requests", HrOvertimeRequest(company_id=cid, tenant_id=tid, branch_id=bid, doc_no=f"OT-{year}-{idx:04d}", doc_date=date(year, m, 18), status="APPROVED" if m < 12 else "SUBMITTED", employee_id=employees[idx % len(employees)].id, ot_date=date(year, m, 19), ot_type="WEEKEND", planned_hours=Decimal("4.00"), actual_hours=Decimal("4.00"), rate_multiplier=Decimal("1.50"), notes="Year-end inventory & peak support"))

        if not (await db.execute(select(PaySalaryStructure.id).where(PaySalaryStructure.company_id == cid).limit(1))).scalar_one_or_none():
            _add("salary_structures", PaySalaryStructure(company_id=cid, tenant_id=tid, branch_id=bid, code="KH-STD-2026", name="Cambodia Standard NSSF + ToS Structure", components=["BASIC", "ALLOW", "OT", "NSSF_EE", "TOS"], pay_frequency="MONTHLY"))

        if employees and not (await db.execute(select(PayLoan.id).where(PayLoan.company_id == cid).limit(1))).scalar_one_or_none():
            _add("pay_loans", PayLoan(company_id=cid, tenant_id=tid, branch_id=bid, employee_id=employees[2].id, principal_usd=Decimal("600.0000"), monthly_installment_usd=Decimal("50.0000"), remaining_balance_usd=Decimal("150.0000"), status="ACTIVE"))

        if payslips and not (await db.execute(select(PayPayslipLine.id).where(PayPayslipLine.company_id == cid).limit(1))).scalar_one_or_none():
            for ps in payslips[:24]:
                _add("payslip_lines", PayPayslipLine(company_id=cid, tenant_id=tid, branch_id=bid, payslip_id=ps.id, line_type="EARNING", code="BASIC", description="Basic Monthly Salary", amount_base=ps.basic_salary_usd))
                _add("payslip_lines", PayPayslipLine(company_id=cid, tenant_id=tid, branch_id=bid, payslip_id=ps.id, line_type="EARNING", code="ALLOW", description="Transport & Meal Allowance", amount_base=ps.allowances_usd))
                _add("payslip_lines", PayPayslipLine(company_id=cid, tenant_id=tid, branch_id=bid, payslip_id=ps.id, line_type="DEDUCTION", code="NSSF", description="NSSF Pension 2%", amount_base=round_money(ps.nssf_ee_khr / Decimal("4080"))))

        # ── 11. Banking, Cash Closings, KHQR, FX Revaluation & Tax Ledger ───────────
        if not (await db.execute(select(CashClosing.id).where(CashClosing.company_id == cid).limit(1))).scalar_one_or_none():
            for m in range(1, 13):
                last_day = calendar.monthrange(year, m)[1]
                bal = Decimal("3200.0000") + Decimal(m * 180)
                _add("cash_closings", CashClosing(company_id=cid, tenant_id=tid, branch_id=bid, bank_account_id=cash_bank.id, closing_date=date(year, m, last_day), expected_balance_base=bal, counted_balance_base=bal, variance_base=Decimal("0.0000"), status="APPROVED"))

        if not (await db.execute(select(CshFundTransfer.id).where(CshFundTransfer.company_id == cid).limit(1))).scalar_one_or_none():
            for m in range(1, 13):
                _add("fund_transfers", CshFundTransfer(company_id=cid, tenant_id=tid, branch_id=bid, doc_no=f"FT-{year}-{m:04d}", doc_date=date(year, m, 26), status="POSTED", from_account_id=cash_bank.id, to_account_id=aba_bank.id, amount_from=Decimal("1500.0000"), amount_to=Decimal("1500.0000"), reference_no=f"ABA-DEP-{year}{m:02d}", notes="Monthly cash drawer sweep to ABA USD"))

        if not (await db.execute(select(CshBankStatementImport.id).where(CshBankStatementImport.company_id == cid).limit(1))).scalar_one_or_none():
            for m in range(1, 13):
                last_day = calendar.monthrange(year, m)[1]
                _add("bank_statement_imports", CshBankStatementImport(company_id=cid, tenant_id=tid, branch_id=bid, cash_bank_account_id=aba_bank.id, statement_date_from=date(year, m, 1), statement_date_to=date(year, m, last_day), opening_balance=Decimal(45000 + m * 2100), closing_balance=Decimal(47100 + m * 2100), file_key=f"statements/aba-{year}-{m:02d}.csv"))

        if not (await db.execute(select(PosKhqrTransaction.id).where(PosKhqrTransaction.company_id == cid).limit(1))).scalar_one_or_none():
            for idx, po in enumerate(pos_orders[:12], start=1):
                _add("khqr_transactions", PosKhqrTransaction(company_id=cid, tenant_id=tid, branch_id=bid, source_type="POS_ORDER", source_id=po.id, bill_number=po.doc_no, currency_code="USD", amount=po.total_usd, qr_payload=f"00020101021230440010abaakhppxx5204599953038405405{po.total_usd}5802KH6304ABCD", status="PAID", paid_at=datetime.now(timezone.utc), external_ref=f"BAKONG-{year}-{idx:05d}", expires_at=datetime(year, 12, 31, 23, 59, tzinfo=timezone.utc)))

        if not (await db.execute(select(AccTaxLedgerEntry.id).where(AccTaxLedgerEntry.company_id == cid).limit(1))).scalar_one_or_none():
            for inv in sales_invoices:
                inv_tax_base = round_money(inv.tax_amount_txn * (inv.fx_rate_to_base or Decimal("1")))
                if inv.invoice_date.year == year and inv_tax_base > 0:
                    _add("tax_ledger_entries", AccTaxLedgerEntry(company_id=cid, tenant_id=tid, branch_id=bid, tax_type="OUTPUT_VAT", source_doc_type="SALES_INVOICE", source_doc_id=inv.id, posting_date=inv.invoice_date, taxable_base=inv.subtotal_txn, tax_amount_base=inv_tax_base))
            for b in bills:
                bill_tax_base = round_money(b.tax_amount_txn * (b.fx_rate_to_base or Decimal("1")))
                if b.bill_date.year == year and bill_tax_base > 0:
                    _add("tax_ledger_entries", AccTaxLedgerEntry(company_id=cid, tenant_id=tid, branch_id=bid, tax_type="INPUT_VAT", source_doc_type="SUPPLIER_BILL", source_doc_id=b.id, posting_date=b.bill_date, taxable_base=b.subtotal_txn, tax_amount_base=bill_tax_base))

        if not (await db.execute(select(AccFxRevaluationRun.id).where(AccFxRevaluationRun.company_id == cid).limit(1))).scalar_one_or_none():
            for m in (3, 6, 9, 12):
                last_day = calendar.monthrange(year, m)[1]
                _add("fx_revaluation_runs", AccFxRevaluationRun(company_id=cid, tenant_id=tid, branch_id=bid, reval_date=date(year, m, last_day), currency="KHR", closing_rate=Decimal("0.00024450"), gain_loss_base=Decimal("18.4000"), status="POSTED"))

        # Ensure all 12 monthly Cambodia GDT VAT + WHT + ToS tax filings exist
        existing_filings = {
            (f.form_code, f.tax_year, f.tax_month)
            for f in (await db.execute(select(AccCambodiaTaxFiling).where(AccCambodiaTaxFiling.company_id == cid, AccCambodiaTaxFiling.tax_year == year))).scalars().all()
        }
        for m in range(1, 13):
            if ("GDT_VAT_WHT_MONTHLY", year, m) not in existing_filings:
                taxable_sales = Decimal(14500 + m * 1250)
                out_vat = round_money(taxable_sales * Decimal("0.10"))
                in_vat = round_money(out_vat * Decimal("0.62"))
                _add(
                    "acc_cambodia_tax_filings",
                    AccCambodiaTaxFiling(
                        company_id=cid,
                        tenant_id=tid,
                        branch_id=bid,
                        form_code="GDT_VAT_WHT_MONTHLY",
                        tax_year=year,
                        tax_month=m,
                        status="FILED" if m < 12 else "COMPUTED",
                        filing_date=date(year, m, min(20, calendar.monthrange(year, m)[1])),
                        taxable_sales_base=taxable_sales,
                        output_vat_base=out_vat,
                        input_vat_base=in_vat,
                        net_vat_payable_base=round_money(out_vat - in_vat),
                        wht_tax_base=Decimal("185.0000"),
                        tos_tax_khr=Decimal("425000.0000"),
                        ptoi_base=round_money(taxable_sales * Decimal("0.01")),
                    ),
                )

        # ── 12. Approvals, Delegations, Templates, Integrations, Backups & DMS ──────
        if not (await db.execute(select(AprRule.id).where(AprRule.company_id == cid).limit(1))).scalar_one_or_none():
            for doc_type, step, min_amt, role_code in [
                ("PURCHASE_ORDER", 1, Decimal("500.0000"), "BRANCH_MANAGER"),
                ("PURCHASE_ORDER", 2, Decimal("5000.0000"), "FINANCE_MANAGER"),
                ("SALES_ORDER", 1, Decimal("10000.0000"), "GENERAL_MANAGER"),
                ("EXPENSE_CLAIM", 1, Decimal("250.0000"), "FINANCE_MANAGER"),
                ("PAYROLL_RUN", 1, Decimal("100.0000"), "BUSINESS_OWNER"),
            ]:
                _add("apr_rules", AprRule(company_id=cid, tenant_id=tid, branch_id=bid, document_type=doc_type, step_order=step, min_amount_base=min_amt, approver_role_code=role_code))

        if not (await db.execute(select(AprWorkflow.id).where(AprWorkflow.company_id == cid).limit(1))).scalar_one_or_none():
            wf = AprWorkflow(company_id=cid, tenant_id=tid, branch_id=bid, document_type="PURCHASE_ORDER", name="PO Two-Tier SoD Control")
            db.add(wf)
            await db.flush()
            _add("approval_workflow_steps", AprWorkflowStep(company_id=cid, tenant_id=tid, branch_id=bid, workflow_id=wf.id, step_order=1, min_amount_base=Decimal("500.0000"), approver_role_code="FINANCE_MANAGER"))

        if admin and finance and not (await db.execute(select(AprDelegation.id).where(AprDelegation.company_id == cid).limit(1))).scalar_one_or_none():
            _add("approval_delegations", AprDelegation(company_id=cid, tenant_id=tid, branch_id=bid, delegator_user_id=admin.id, delegate_user_id=finance.id, start_date=date(year, 12, 1), end_date=date(year, 12, 20), is_active=True))

        if not (await db.execute(select(SysIntegrationEndpoint.id).where(SysIntegrationEndpoint.company_id == cid).limit(1))).scalar_one_or_none():
            for name, prov, url in [
                ("Cambodia GDT CamInvoice API", "CAMINVOICE", "https://caminvoice.gdt.gov.kh/api/v1"),
                ("NBC Bakong KHQR Webhook", "BAKONG_KHQR", "https://api-bakong.nbc.gov.kh/v1/khqr"),
                ("ERP Telegram Finance Alert Bot", "TELEGRAM", "https://api.telegram.org/bot/sendMessage"),
                ("ZKTeco Biometric Office Gate", "BIOMETRIC", "https://biometric.local/iclock/cdata"),
            ]:
                ep = SysIntegrationEndpoint(company_id=cid, tenant_id=tid, branch_id=bid, name=name, provider=prov, endpoint_url=url, is_active=True)
                db.add(ep)
                await db.flush()
                _add("integration_logs", SysIntegrationLog(company_id=cid, tenant_id=tid, branch_id=bid, endpoint_id=ep.id, direction="OUTBOUND", status_code=200))

        if not (await db.execute(select(DmsTemplate.id).where(DmsTemplate.company_id == cid).limit(1))).scalar_one_or_none():
            for code, n_en, n_km in [
                ("TAX_INV_A4", "Cambodia GDT Tax Invoice (A4 Bilingual)", "វិក្កយបត្រអាករ A4"),
                ("POS_80MM", "Retail Thermal Receipt (80mm Dual Currency)", "បង្កាន់ដៃលក់រាយ 80mm"),
                ("PAYSLIP_A4", "Cambodia NSSF & ToS Payslip", "ប័ណ្ណបើកប្រាក់ខែ ប.ស.ស."),
            ]:
                _add("document_templates", DmsTemplate(company_id=cid, tenant_id=tid, branch_id=bid, code=code, name_en=n_en, name_km=n_km, html_template=f"<html><body><h1>{n_en}</h1></body></html>", is_default=True))

        if exp_claims and not (await db.execute(select(DmsDocument.id).where(DmsDocument.company_id == cid).limit(1))).scalar_one_or_none():
            for idx, cl in enumerate(exp_claims[:6], start=1):
                _add("dms_documents", DmsDocument(company_id=cid, tenant_id=tid, branch_id=bid, entity_type="EXPENSE_CLAIM", entity_id=cl.id, file_name=f"receipt-{year}-{idx:03d}.pdf", mime_type="application/pdf", size_bytes=124800 + idx * 1024, object_key=f"dms/{cid}/expenses/receipt-{year}-{idx:03d}.pdf"))

        if not (await db.execute(select(SysBackupRun.id).where(SysBackupRun.company_id == cid).limit(1))).scalar_one_or_none():
            for m in range(1, 13):
                _add("backup_runs", SysBackupRun(company_id=cid, tenant_id=tid, branch_id=bid, storage_uri=f"minio://erp-backups/{year}/sme_erp_{year}_{m:02d}.sql.gz", status="COMPLETED", size_bytes=18_500_000 + m * 420_000, checksum_sha256=f"{year:04d}{m:02d}a1b2c3d4e5f6"))

        if not (await db.execute(select(SysImportJob.id).where(SysImportJob.company_id == cid).limit(1))).scalar_one_or_none():
            _add("import_jobs", SysImportJob(company_id=cid, tenant_id=tid, branch_id=bid, entity_type="PRODUCTS", file_name="cambodia_2026_catalog.csv", status="COMPLETED", total_rows=24, success_rows=24, error_rows=0))
            _add("import_jobs", SysImportJob(company_id=cid, tenant_id=tid, branch_id=bid, entity_type="PEACHTREE_PTB", file_name="sage50_legacy_2025.ptb", status="COMPLETED", total_rows=148, success_rows=148, error_rows=0))

        # Chatter thread samples on top Sales Orders & Leads
        if not (await db.execute(select(DocChatterMessage.id).where(DocChatterMessage.company_id == cid).limit(1))).scalar_one_or_none():
            for so in sales_orders[:3]:
                _add("doc_chatter_messages", DocChatterMessage(company_id=cid, tenant_id=tid, branch_id=bid, entity_type="SALES_ORDER", entity_id=so.id, author_user_id=admin.id, author_name=admin.full_name_en, message_type="NOTE", body=f"Stock reserved at WH-MAIN and customer notified via Telegram for {so.doc_no}."))

        if marker:
            marker.setting_value = {"seeded_at": datetime.now(timezone.utc).isoformat(), "counts": counts}
        else:
            db.add(
                SysSetting(
                    company_id=cid,
                    tenant_id=tid,
                    branch_id=bid,
                    setting_key=f"complete_1y_showcase_{year}",
                    setting_value={"seeded_at": datetime.now(timezone.utc).isoformat(), "counts": counts},
                    description=f"Complete 1-year {year} operational & SRS UI showcase dataset",
                )
            )
        await db.commit()

        # Verify strict accounting invariant Dr == Cr across all posted JEs
        dr, cr = (
            await db.execute(
                select(func.coalesce(func.sum(AccJournalLine.debit_base), 0), func.coalesce(func.sum(AccJournalLine.credit_base), 0))
                .where(AccJournalLine.company_id == cid)
            )
        ).one()
        assert Decimal(dr) == Decimal(cr), f"Trial Balance mismatch: Dr={dr} vs Cr={cr}"

        await redis_manager.delete_pattern(f"dash:{cid}:*")
        return {
            "status": "seeded_complete_1y_showcase",
            "year": year,
            "trial_balance_dr": str(dr),
            "trial_balance_cr": str(cr),
            "inserted_summary": counts,
        }


if __name__ == "__main__":
    print(asyncio.run(seed_complete_1y_showcase()))
