import calendar
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import PORTAL_ROLE_MATRIX, ROLE_MATRIX, expand_role_permissions
from app.core.security import hash_password
from app.core.srs_permissions import SRS_PERMISSIONS
from app.db.base import DEFAULT_TENANT_ID
from app.modules.accounting.models import AccAccount, AccBankAccount, AccFiscalPeriod
from app.modules.admin.models import SysSetting
from app.modules.auth.models import AuthRole, AuthUser, AuthUserRole
from app.modules.docs_notify.models import RptDefinition
from app.modules.srs_models import (
    AuthPermission,
    AuthRolePermission,
    FamAssetCategory,
    HrLeaveType,
    MdmPaymentTerm,
    PaySalaryComponent,
    SysFeatureFlag,
)
from app.modules.crm.models import CrmCustomer
from app.modules.hr.models import HrEmployee
from app.modules.inventory.models import WmsBin, WmsWarehouse
from app.modules.mdm.models import MdmPaymentMethod, MdmProduct, MdmTax, MdmUom
from app.modules.org.models import OrgBranch, OrgCompany, OrgCostCenter, OrgDepartment, OrgTenant
from app.modules.payroll.models import PayStatutoryConfig
from app.modules.pos.models import PosTerminal
from app.modules.purchasing.models import PurSupplier

STANDARD_COA = [
    ("1110", "Cash on Hand", "សាច់ប្រាក់ក្នុងដៃ", "ASSET", "DEBIT", True, "CASH"),
    ("1120", "ABA Bank USD", "គណនីធនាគារ ABA USD", "ASSET", "DEBIT", True, "CASH"),
    ("1125", "Cash KHR", "សាច់ប្រាក់រៀល", "ASSET", "DEBIT", True, "CASH"),
    ("1210", "Accounts Receivable", "គណនីត្រូវទទួល", "ASSET", "DEBIT", True, "AR"),
    ("1250", "Input VAT", "អាករលើតម្លៃបន្ថែមធាតុចូល", "ASSET", "DEBIT", False, None),
    ("1260", "Vendor Prepayments", "ការបង់ប្រាក់ជាមុនឱ្យអ្នកផ្គត់ផ្គង់", "ASSET", "DEBIT", False, None),
    ("1310", "Merchandise Inventory", "សន្និធិទំនិញ", "ASSET", "DEBIT", True, "INV"),
    ("1520", "Motor Vehicles & Equipment", "យានយន្ត និងសម្ភារៈ", "ASSET", "DEBIT", False, None),
    ("1590", "Accumulated Depreciation", "រំលស់បង្គរ", "ASSET", "CREDIT", False, None),
    ("2110", "Accounts Payable", "គណនីត្រូវបង់", "LIABILITY", "CREDIT", True, "AP"),
    ("2120", "GRNI Clearing", "ទំនិញទទួលមិនទាន់ចេញវិក្កយបត្រ", "LIABILITY", "CREDIT", False, None),
    ("2130", "Employee Expense Payable", "ប្រាក់ត្រូវបង់ឱ្យបុគ្គលិក", "LIABILITY", "CREDIT", False, None),
    ("2140", "Customer Advances", "ប្រាក់កក់អតិថិជន", "LIABILITY", "CREDIT", False, None),
    ("2151", "Salaries Payable", "ប្រាក់បៀវត្សរ៍ត្រូវបង់", "LIABILITY", "CREDIT", False, None),
    ("2152", "Tax on Salary Payable", "ពន្ធលើប្រាក់បៀវត្សរ៍ត្រូវបង់", "LIABILITY", "CREDIT", False, None),
    ("2153", "NSSF Contributions Payable", "ភាគទាន ប.ស.ស ត្រូវបង់", "LIABILITY", "CREDIT", False, None),
    ("2210", "Output VAT Payable", "អាករលើតម្លៃបន្ថែមធាតុចេញ", "LIABILITY", "CREDIT", False, None),
    ("3100", "Owner Capital & Opening Equity", "ដើមទុនម្ចាស់", "EQUITY", "CREDIT", False, None),
    ("3200", "Retained Earnings", "ប្រាក់ចំណេញរក្សាទុក", "EQUITY", "CREDIT", False, None),
    ("4100", "Sales Revenue", "ចំណូលពីការលក់", "REVENUE", "CREDIT", False, None),
    ("4190", "Sales Returns & Allowances", "ការបង្វិលទំនិញលក់", "REVENUE", "DEBIT", False, None),
    ("4810", "Gain on Asset Disposal", "ចំណេញពីការលក់ទ្រព្យសកម្ម", "REVENUE", "CREDIT", False, None),
    ("4820", "Realized FX Gain", "ចំណេញពីអត្រាប្តូរប្រាក់", "REVENUE", "CREDIT", False, None),
    ("5100", "Cost of Goods Sold", "ថ្លៃដើមទំនិញលក់", "COGS", "DEBIT", False, None),
    ("5200", "Inventory Shrinkage & Adjustment", "ការកែតម្រូវសន្និធិ", "COGS", "DEBIT", False, None),
    ("5300", "Manufacturing Absorption", "ថ្លៃដើមផលិតកម្មបែងចែក", "COGS", "CREDIT", False, None),
    ("6110", "Salaries & Wages Expense", "ចំណាយប្រាក់បៀវត្សរ៍", "EXPENSE", "DEBIT", False, None),
    ("6120", "Employer NSSF Expense", "ចំណាយ ប.ស.ស និយោជក", "EXPENSE", "DEBIT", False, None),
    ("6210", "General Operating Expense", "ចំណាយប្រតិបត្តិការទូទៅ", "EXPENSE", "DEBIT", False, None),
    ("6410", "Depreciation Expense", "ចំណាយរំលស់", "EXPENSE", "DEBIT", False, None),
    ("6820", "Realized FX Loss", "ខាតពីអត្រាប្តូរប្រាក់", "EXPENSE", "DEBIT", False, None),
    # Additional SRS v1.0 Appendix F COA accounts
    ("1111", "Cash on Hand (KHR)", "សាច់ប្រាក់ក្នុងដៃ (រៀល)", "ASSET", "DEBIT", True, "CASH"),
    ("1122", "Bank Account (KHR)", "គណនីធនាគារ (រៀល)", "ASSET", "DEBIT", True, "CASH"),
    ("1130", "Bakong KHQR Clearing", "គណនីទូទាត់ KHQR", "ASSET", "DEBIT", True, "CASH"),
    ("1200", "Accounts Receivable (SRS Control)", "គណនីត្រូវទទួល (គណនីគ្រប់គ្រង)", "ASSET", "DEBIT", True, "AR"),
    ("1300", "Inventory - Merchandise (SRS)", "សន្និធិទំនិញពាណិជ្ជកម្ម", "ASSET", "DEBIT", True, "INV"),
    ("1320", "Inventory - Work In Progress", "សន្និធិកំពុងផលិត", "ASSET", "DEBIT", False, None),
    ("1330", "Inventory - Finished Goods", "សន្និធិផលិតផលសម្រេច", "ASSET", "DEBIT", False, None),
    ("1350", "Inventory In-Transit", "សន្និធិកំពុងដឹកជញ្ជូន", "ASSET", "DEBIT", False, None),
    ("1400", "Input VAT (GDT)", "អាករលើតម្លៃបន្ថែមធាតុចូល", "ASSET", "DEBIT", False, None),
    ("1410", "Prepayment of Tax on Income", "បុរេប្រទានពន្ធលើប្រាក់ចំណូល", "ASSET", "DEBIT", False, None),
    ("1500", "Fixed Assets at Cost", "ទ្រព្យសកម្មរយៈពេលវែងតាមថ្លៃដើម", "ASSET", "DEBIT", False, None),
    ("1600", "Employee Advances", "ប្រាក់បុរេប្រទានបុគ្គលិក", "ASSET", "DEBIT", False, None),
    ("2100", "Accounts Payable (SRS Control)", "គណនីត្រូវបង់ (គណនីគ្រប់គ្រង)", "LIABILITY", "CREDIT", True, "AP"),
    ("2150", "Customer Advances (SRS)", "ប្រាក់កក់អតិថិជន", "LIABILITY", "CREDIT", False, None),
    ("2200", "Output VAT Payable (GDT)", "អាករលើតម្លៃបន្ថែមធាតុចេញ", "LIABILITY", "CREDIT", False, None),
    ("2220", "Withholding Tax Payable", "ពន្ធកាត់ទុកត្រូវបង់", "LIABILITY", "CREDIT", False, None),
    ("2230", "Tax on Salary & NSSF Payable", "ពន្ធប្រាក់បៀវត្ស និង ប.ស.ស ត្រូវបង់", "LIABILITY", "CREDIT", False, None),
    ("2300", "Salaries Payable (Control)", "ប្រាក់បៀវត្សត្រូវបង់", "LIABILITY", "CREDIT", False, None),
    ("2310", "Employee Expense Claims Payable", "សំណងចំណាយបុគ្គលិកត្រូវបង់", "LIABILITY", "CREDIT", False, None),
    ("3300", "Current Year Earnings", "ប្រាក់ចំណេញឆ្នាំបច្ចុប្បន្ន", "EQUITY", "CREDIT", False, None),
    ("4110", "Sales Returns & Allowances (SRS)", "ការបង្វិលទំនិញលក់", "REVENUE", "DEBIT", False, None),
    ("4200", "Service & Project Revenue", "ចំណូលសេវាកម្ម និងគម្រោង", "REVENUE", "CREDIT", False, None),
    ("4800", "Realized FX Gain (SRS)", "ចំណេញពីអត្រាប្តូរប្រាក់", "REVENUE", "CREDIT", False, None),
    ("5110", "Purchase Price Variance", "ភាពខុសគ្នានៃតម្លៃទិញ", "COGS", "DEBIT", False, None),
    ("5120", "Inventory Gain/Loss", "ចំណេញ/ខាតពីសន្និធិ", "COGS", "DEBIT", False, None),
    ("5210", "Applied Labor & Overhead", "កម្លាំងពលកម្ម និងចំណាយផលិតកម្មបែងចែក", "COGS", "CREDIT", False, None),
    ("6900", "Rounding / Cash Over-Short", "ការបង្គត់លេខ / សាច់ប្រាក់លើស-ខ្វះ", "EXPENSE", "DEBIT", False, None),
]


async def _ensure_tenant_and_srs_coa(db: AsyncSession, company_id) -> None:
    tenant = (await db.execute(select(OrgTenant).where(OrgTenant.id == DEFAULT_TENANT_ID))).scalar_one_or_none()
    if not tenant:
        db.add(
            OrgTenant(
                id=DEFAULT_TENANT_ID,
                code="DEFAULT",
                name="ICT BMC Default Enterprise Tenant",
                plan_code="ENTERPRISE",
                status="ACTIVE",
            )
        )
        await db.flush()

    existing_codes = set(
        (await db.execute(select(AccAccount.code).where(AccAccount.company_id == company_id))).scalars().all()
    )
    for code, name_en, name_km, acct_type, norm, is_ctrl, sub in STANDARD_COA:
        if code not in existing_codes:
            db.add(
                AccAccount(
                    company_id=company_id,
                    tenant_id=DEFAULT_TENANT_ID,
                    code=code,
                    name_en=name_en,
                    name_km=name_km,
                    account_type=acct_type,
                    normal_balance=norm,
                    is_control_account=is_ctrl,
                    control_subledger=sub,
                    currency="KHR" if "KHR" in name_en else "USD",
                )
            )
    await db.flush()

    # Seed SRS v1.0 Permission Catalogue (616+ codes) idempotently
    existing_perm_rows = (await db.execute(select(AuthPermission))).scalars().all()
    perm_by_code = {p.code: p for p in existing_perm_rows}
    for code, mod_code, res, act, desc in SRS_PERMISSIONS:
        if code not in perm_by_code:
            p = AuthPermission(code=code, module_code=mod_code, resource=res, action=act, description=desc)
            db.add(p)
            perm_by_code[code] = p
    await db.flush()

    # Link role_permissions for company roles
    roles = (await db.execute(select(AuthRole).where(AuthRole.company_id == company_id))).scalars().all()
    existing_rp_pairs = set(
        (await db.execute(select(AuthRolePermission.role_id, AuthRolePermission.permission_id).where(AuthRolePermission.company_id == company_id))).all()
    )
    for role in roles:
        expanded_perms, _ = expand_role_permissions([role.code])
        for pcode in expanded_perms:
            pobj = perm_by_code.get(pcode)
            if pobj and (role.id, pobj.id) not in existing_rp_pairs:
                db.add(AuthRolePermission(company_id=company_id, role_id=role.id, permission_id=pobj.id))
                existing_rp_pairs.add((role.id, pobj.id))

    # Seed SRS Baseline Configs (feature_flags, report_definitions, payment_terms, leave_types, salary_components, asset_categories)
    existing_flags = set((await db.execute(select(SysFeatureFlag.feature_code).where(SysFeatureFlag.company_id == company_id))).scalars().all())
    for fc, enb in [("module.MFG", True), ("module.PRJ", True), ("module.FA", True), ("pos.khqr", True), ("crm.loyalty", True)]:
        if fc not in existing_flags:
            db.add(SysFeatureFlag(company_id=company_id, feature_code=fc, enabled=enb, settings={}))

    from app.modules.reports.router import STANDARD_REPORTS
    existing_rpts = set((await db.execute(select(RptDefinition.report_code).where(RptDefinition.company_id == company_id))).scalars().all())
    for rpt in STANDARD_REPORTS:
        if rpt["id"] not in existing_rpts:
            db.add(RptDefinition(company_id=company_id, report_code=rpt["id"], category=rpt["category"], name_en=rpt["name_en"], name_km=rpt["name_km"]))

    existing_terms = set((await db.execute(select(MdmPaymentTerm.code).where(MdmPaymentTerm.company_id == company_id))).scalars().all())
    for tcode, tname, days in [("CASH", "Cash on Delivery", 0), ("NET15", "Net 15 Days", 15), ("NET30", "Net 30 Days", 30)]:
        if tcode not in existing_terms:
            db.add(MdmPaymentTerm(company_id=company_id, code=tcode, name=tname, due_days=days))

    existing_ltypes = set((await db.execute(select(HrLeaveType.code).where(HrLeaveType.company_id == company_id))).scalars().all())
    for lcode, lname, paid, ent in [("ANNUAL", "Annual Leave", True, Decimal("18.00")), ("SICK", "Sick Leave", True, Decimal("10.00")), ("MATERNITY", "Maternity Leave", True, Decimal("90.00")), ("UNPAID", "Unpaid Leave", False, None)]:
        if lcode not in existing_ltypes:
            db.add(HrLeaveType(company_id=company_id, code=lcode, name=lname, is_paid=paid, annual_entitlement_days=ent))

    acct_rows = (await db.execute(select(AccAccount).where(AccAccount.company_id == company_id))).scalars().all()
    acct_map = {a.code: a.id for a in acct_rows}
    if "6110" in acct_map and "2151" in acct_map:
        existing_comps = set((await db.execute(select(PaySalaryComponent.code).where(PaySalaryComponent.company_id == company_id))).scalars().all())
        for sc_code, sc_name, sc_type, sc_tax, sc_nssf, gl_code in [
            ("BASIC", "Base Salary", "earning", True, True, "6110"),
            ("SENIORITY", "Seniority Indemnity", "earning", False, False, "6110"),
            ("MEAL", "Meal Allowance", "allowance", True, True, "6110"),
            ("NSSF_EE", "NSSF Employee Deduction", "deduction", False, False, "2153" if "2153" in acct_map else "2151"),
            ("TOS", "Tax on Salary", "deduction", False, False, "2152" if "2152" in acct_map else "2151"),
        ]:
            if sc_code not in existing_comps and gl_code in acct_map:
                db.add(PaySalaryComponent(company_id=company_id, code=sc_code, name=sc_name, component_type=sc_type, taxable_tos=sc_tax, nssf_contributable=sc_nssf, gl_account_id=acct_map[gl_code]))

    if "1520" in acct_map and "1590" in acct_map and "6410" in acct_map:
        existing_acats = set((await db.execute(select(FamAssetCategory.code).where(FamAssetCategory.company_id == company_id))).scalars().all())
        for ac_code, ac_name, life in [("IT-EQUIP", "IT & Computer Equipment", 36), ("VEHICLES", "Motor Vehicles", 60), ("FURNITURE", "Office Furniture", 60)]:
            if ac_code not in existing_acats:
                db.add(FamAssetCategory(company_id=company_id, code=ac_code, name=ac_name, useful_life_months=life, asset_account_id=acct_map["1520"], accum_depr_account_id=acct_map["1590"], depr_expense_account_id=acct_map["6410"]))

    # Ensure CUSTOMER portal role & demo customer account (`customer` / `Customer@2026!`) exist idempotently
    cust_role = (
        await db.execute(select(AuthRole).where(AuthRole.company_id == company_id, AuthRole.code == "CUSTOMER"))
    ).scalar_one_or_none()
    if not cust_role:
        cspec = PORTAL_ROLE_MATRIX["CUSTOMER"]
        cust_role = AuthRole(
            company_id=company_id,
            code="CUSTOMER",
            name_en="Customer",
            scope=cspec["scope"],
            permissions=sorted(cspec["permissions"]),
            confidential_scopes=sorted(cspec["confidential"]),
        )
        db.add(cust_role)
        await db.flush()

    cust_user = (
        await db.execute(select(AuthUser).where(AuthUser.company_id == company_id, AuthUser.username == "customer"))
    ).scalar_one_or_none()
    if not cust_user:
        first_branch = (
            await db.execute(select(OrgBranch).where(OrgBranch.company_id == company_id).limit(1))
        ).scalar_one_or_none()
        pw_hash = hash_password("Customer@2026!")
        cust_user = AuthUser(
            company_id=company_id,
            tenant_id=DEFAULT_TENANT_ID,
            username="customer",
            email="customer@mekongdist.com",
            full_name_en="Mekong Distribution Co., Ltd.",
            full_name_km="ក្រុមហ៊ុន មេគង្គ ចែកចាយ",
            phone="+855 12 888 999",
            password_hash=pw_hash,
            password_history=[pw_hash],
            assigned_branch_ids=[str(first_branch.id)] if first_branch else [],
            is_super_admin=False,
        )
        db.add(cust_user)
        await db.flush()
        db.add(AuthUserRole(company_id=company_id, user_id=cust_user.id, role_id=cust_role.id))

    mekong = (
        await db.execute(
            select(CrmCustomer).where(CrmCustomer.company_id == company_id, CrmCustomer.customer_code == "CUST-00001")
        )
    ).scalar_one_or_none()
    if mekong and not mekong.email:
        mekong.email = "customer@mekongdist.com"
        mekong.customer_tier = "GOLD"
        mekong.loyalty_points = Decimal("1250.00")
        mekong.address = "St. 271, Sangkat Tuol Tumpung, Khan Chamkarmon, Phnom Penh"


async def seed_initial_data(db: AsyncSession) -> dict:
    """Idempotently seed baseline Cambodia SME-ERP company, COA, statutory tables, and demo users."""
    existing = (await db.execute(select(OrgCompany).where(OrgCompany.code == "ICT-BMC"))).scalar_one_or_none()
    if existing:
        await _ensure_tenant_and_srs_coa(db, existing.id)
        await db.commit()
        return {"status": "already_seeded", "company_id": str(existing.id)}

    tenant = (await db.execute(select(OrgTenant).where(OrgTenant.id == DEFAULT_TENANT_ID))).scalar_one_or_none()
    if not tenant:
        db.add(OrgTenant(id=DEFAULT_TENANT_ID, code="DEFAULT", name="ICT BMC Default Enterprise Tenant"))
        await db.flush()

    company = OrgCompany(
        tenant_id=DEFAULT_TENANT_ID,
        code="ICT-BMC",
        legal_name_en="ICT BMC Enterprise Trading Co., Ltd.",
        legal_name_km="ក្រុមហ៊ុន អាយស៊ីធី ប៊ីអឹមស៊ី អ៊ិនធើប្រាយ ខូអិលធីឌី",
        vat_tin="K002-901234567",
        base_currency="USD",
        address_en="Phnom Penh, Kingdom of Cambodia",
        address_km="រាជធានីភ្នំពេញ ព្រះរាជាណាចក្រកម្ពុជា",
    )
    db.add(company)
    await db.flush()

    branch = OrgBranch(
        company_id=company.id,
        code="PP-HQ",
        name_en="Phnom Penh Headquarters",
        name_km="ស្នាក់ការកណ្តាលភ្នំពេញ",
        phone="+855 23 900 100",
    )
    db.add(branch)
    await db.flush()

    dept = OrgDepartment(company_id=company.id, code="FIN-OPS", name_en="Finance & Operations", name_km="ហិរញ្ញវត្ថុ និងប្រតិបត្តិការ")
    db.add(dept)
    await db.flush()

    cc = OrgCostCenter(company_id=company.id, department_id=dept.id, code="CC-HQ", name_en="HQ Cost Center", name_km="មជ្ឈមណ្ឌលចំណាយកណ្តាល")
    db.add(cc)

    wh = WmsWarehouse(company_id=company.id, branch_id=branch.id, code="WH-MAIN", name_en="Phnom Penh Main Warehouse", name_km="ឃ្លាំងកណ្តាលភ្នំពេញ")
    db.add(wh)
    await db.flush()
    branch.default_warehouse_id = wh.id

    db.add(WmsBin(company_id=company.id, warehouse_id=wh.id, zone_type="PICK_FACE", code="A-01-01"))
    db.add(PosTerminal(company_id=company.id, branch_id=branch.id, code="POS-01", name="Front Counter 01", warehouse_id=wh.id))

    # Fiscal periods for 2026
    for month in range(1, 13):
        last_day = calendar.monthrange(2026, month)[1]
        db.add(
            AccFiscalPeriod(
                company_id=company.id,
                fiscal_year=2026,
                period_number=month,
                period_code=f"2026-{month:02d}",
                start_date=date(2026, month, 1),
                end_date=date(2026, month, last_day),
                status="OPEN",
            )
        )

    # Chart of Accounts & Bank Accounts
    acct_map = {}
    for code, name_en, name_km, acct_type, norm, is_ctrl, sub in STANDARD_COA:
        acct = AccAccount(
            company_id=company.id,
            code=code,
            name_en=name_en,
            name_km=name_km,
            account_type=acct_type,
            normal_balance=norm,
            is_control_account=is_ctrl,
            control_subledger=sub,
            currency="USD",
        )
        db.add(acct)
        acct_map[code] = acct
    await db.flush()

    db.add(
        AccBankAccount(
            company_id=company.id,
            branch_id=branch.id,
            code="CASH-USD",
            name_en="Main Cash Safe USD",
            name_km="ទូដែកប្រាក់ដុល្លារ",
            account_kind="CASH",
            currency="USD",
            gl_account_id=acct_map["1110"].id,
        )
    )
    db.add(
        AccBankAccount(
            company_id=company.id,
            branch_id=branch.id,
            code="ABA-USD",
            name_en="ABA Bank Current USD",
            name_km="ធនាគារ ABA USD",
            account_kind="BANK",
            bank_name="ABA Bank",
            currency="USD",
            gl_account_id=acct_map["1120"].id,
        )
    )

    # Roles & Demo Users (Owner/Admin, Finance Manager, Accountant, Cashier)
    role_map = {}
    for role_code, spec in ROLE_MATRIX.items():
        r = AuthRole(
            company_id=company.id,
            code=role_code,
            name_en=role_code.replace("_", " ").title(),
            scope=spec["scope"],
            permissions=sorted(spec["permissions"]),
            confidential_scopes=sorted(spec["confidential"]),
        )
        db.add(r)
        role_map[role_code] = r
    await db.flush()

    demo_users = [
        ("admin", "admin@ictbmc.com", "System Owner", "ម្ចាស់ប្រព័ន្ធ", "Admin@2026!", ["COMPANY_ADMIN", "BUSINESS_OWNER", "INVENTORY_MANAGER", "PURCHASING_MANAGER", "SALES_MANAGER", "WAREHOUSE_STAFF"], True),
        ("finance", "finance@ictbmc.com", "Sokha Chea (Finance Mgr)", "ជា សុខា", "Finance@2026!", ["FINANCE_MANAGER"], False),
        ("accountant", "accountant@ictbmc.com", "Dara Chan (Accountant)", "ចាន់ ដារ៉ា", "Acct@2026!", ["ACCOUNTANT"], False),
        ("cashier", "cashier@ictbmc.com", "Bopha Keo (Cashier)", "កែវ បុប្ផា", "Cashier@2026!", ["CASHIER"], False),
        ("payroll", "payroll@ictbmc.com", "Vannak Mao (Payroll Off)", "ម៉ៅ វណ្ណៈ", "Payroll@2026!", ["PAYROLL_OFFICER"], False),
    ]
    for uname, email, en, km, pw, rcodes, is_sa in demo_users:
        pw_hash = hash_password(pw)
        u = AuthUser(
            company_id=company.id,
            username=uname,
            email=email,
            full_name_en=en,
            full_name_km=km,
            password_hash=pw_hash,
            password_history=[pw_hash],
            assigned_branch_ids=[str(branch.id)],
            is_super_admin=is_sa,
        )
        db.add(u)
        await db.flush()
        for rc in rcodes:
            db.add(AuthUserRole(company_id=company.id, user_id=u.id, role_id=role_map[rc].id))

    # Effective-dated Cambodia Tax & NSSF Config (Prakas 234/26 & Notification 3135/26)
    db.add(MdmTax(company_id=company.id, code="VAT10", name_en="Cambodia Standard VAT 10%", name_km="អាករលើតម្លៃបន្ថែម ១០%", tax_type="VAT", rate_pct=Decimal("10.000"), effective_from=date(2026, 1, 1)))
    db.add(PayStatutoryConfig(company_id=company.id, effective_from=date(2026, 11, 1)))

    # UoM, Products, Customer, Supplier, Employee
    uom_pcs = MdmUom(company_id=company.id, code="PCS", name_en="Pieces", name_km="ឯកតា")
    db.add(uom_pcs)
    await db.flush()

    db.add(MdmProduct(company_id=company.id, sku="LAP-001", barcode="884710000001", name_en="Enterprise Laptop Pro 14", name_km="កុំព្យូទ័រយួរដៃ Pro 14", base_uom_id=uom_pcs.id, costing_method="WAC", sales_price=Decimal("1000.0000"), standard_cost=Decimal("750.0000"), reorder_point=Decimal("5.000000")))
    db.add(MdmProduct(company_id=company.id, sku="PRN-002", barcode="884710000002", name_en="80mm Thermal POS Printer", name_km="ម៉ាស៊ីនព្រីនវិក្កយបត្រ 80mm", base_uom_id=uom_pcs.id, costing_method="FIFO", sales_price=Decimal("120.0000"), standard_cost=Decimal("80.0000"), reorder_point=Decimal("10.000000")))

    db.add(CrmCustomer(company_id=company.id, branch_id=branch.id, customer_code="CUST-00001", name_en="Mekong Distribution Co., Ltd.", name_km="ក្រុមហ៊ុន មេគង្គ ចែកចាយ", phone="+855 12 888 999", vat_tin="K001-100200300", credit_limit_base=Decimal("10000.0000")))
    db.add(PurSupplier(company_id=company.id, supplier_code="SUP-00001", name_en="Phnom Penh Tech Supply", name_km="ផ្គត់ផ្គង់បច្ចេកវិទ្យាភ្នំពេញ", phone="+855 17 555 444", vat_tin="K003-300400500"))
    db.add(HrEmployee(company_id=company.id, branch_id=branch.id, department_id=dept.id, emp_code="EMP-001", full_name_en="Dara Chan", full_name_km="ចាន់ ដារ៉ា", position_title="Senior Accountant", nssf_no="NSSF-10029384", tax_dependents=1, join_date=date(2025, 1, 15), base_salary_usd=Decimal("1000.0000")))

    # Feature flags for optional modules (M11, M12, M19)
    db.add(SysSetting(company_id=company.id, setting_key="feature_flags", setting_value={"M11_MANUFACTURING": True, "M12_PROJECTS": True, "M19_FIXED_ASSETS": True, "M05_CRM_PIPELINE": True}, description="Optional ERP module toggles"))
    await _ensure_tenant_and_srs_coa(db, company.id)

    await db.commit()
    return {"status": "seeded", "company_id": str(company.id)}
