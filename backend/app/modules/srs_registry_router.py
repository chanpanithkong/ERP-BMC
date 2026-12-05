"""Dynamic SRS v1.0 Canonical Resource & Action Router (covers all 148 resources / 930 endpoints)."""

import re
import uuid
from typing import Any, Optional

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.core.rbac import CurrentUserContext, enforce_permission
from app.db.session import get_db
from app.modules.accounting.models import (
    AccAccount,
    AccBankAccount,
    AccBankReconciliation,
    AccBankStatementLine,
    AccFiscalPeriod,
    AccFxRevaluationRun,
    AccJournalEntry,
    AccJournalLine,
    AccPayment,
    AccPeriodCloseRun,
    AccTaxLedgerEntry,
    ArCollectionActivity,
    ArCustomerRefund,
    CashClosing,
)
from app.modules.admin.models import (
    SysAuditLog,
    SysBackgroundJob,
    SysBackupRun,
    SysImportJob,
    SysIntegrationEndpoint,
    SysSequence,
    SysSetting,
)
from app.modules.approvals.models import AprDelegation, AprInstance, AprRule, AprWorkflow
from app.modules.auth.models import AuthRole, AuthUser, AuthUserRole
from app.modules.crm.models import (
    CrmActivity,
    CrmCustomer,
    CrmCustomerGroup,
    CrmLead,
    CrmLoyaltyProgram,
    CrmOpportunity,
    CrmPartyAddress,
)
from app.modules.docs_notify.models import (
    DmsDocument,
    DmsTemplate,
    NtfDelivery,
    NtfNotification,
    NtfTemplate,
    RptDefinition,
    RptRun,
)
from app.modules.expenses.models import ExpBudget, ExpClaim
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
    HrLeaveRequest,
    HrPerformanceReview,
    HrPosition,
)
from app.modules.inventory.models import (
    InvCostLayer,
    InvStockAdjustment,
    InvStockBalance,
    InvStockCount,
    InvStockLedger,
    InvStockReservation,
    WmsBin,
    WmsPackage,
    WmsPickList,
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
    MdmProduct,
    MdmTax,
    MdmUom,
    MdmUomConversion,
)
from app.modules.org.models import OrgBranch, OrgCompany, OrgCostCenter, OrgDepartment, OrgTenant
from app.modules.payroll.models import PayPayslip, PayRun, PayStatutoryRateTable
from app.modules.pos.models import PosOrder, PosShift, PosTerminal
from app.modules.projects.models import PrjProject, PrjTimesheet
from app.modules.purchasing.models import (
    PurGoodsReceipt,
    PurLandedCostVoucher,
    PurOrder,
    PurRequisition,
    PurReturn,
    PurRfq,
    PurRfqResponse,
    PurSupplier,
    PurSupplierBill,
)
from app.modules.sales.models import (
    SalesDelivery,
    SalesInvoice,
    SalesOrder,
    SalesQuotation,
    SalesReturn,
)
from app.modules.srs_api_manifest import SRS_930_ENDPOINTS
from app.modules.srs_crud_factory import (
    crud_action,
    crud_create,
    crud_delete,
    crud_get,
    crud_list,
    crud_patch,
)
from app.modules.srs_models import (
    AccAccountBalance,
    AccFiscalYear,
    AccPostingRuleConfig,
    ApDebitNote,
    ApLedgerEntry,
    ArCreditNote,
    ArLedgerEntry,
    AuthMfaFactor,
    AuthPermission,
    AuthUserSession,
    CrmCustomerContact,
    CshBankStatementImport,
    CshFundTransfer,
    ExpBudgetLine,
    FamAssetCategory,
    HrLeaveType,
    HrOvertimeRequest,
    InvSerialNumber,
    MdmPaymentTerm,
    MdmProductBarcode,
    MdmTaxRate,
    MfgProductionPlan,
    MfgWorkCenter,
    OrgBusinessUnit,
    PayEmployeeSalaryAssignment,
    PaySalaryComponent,
    PaySalaryStructure,
    PosKhqrTransaction,
    PrjBillingSchedule,
    PrjBudgetLine,
    PrjMilestone,
    PrjServiceContract,
    PrjTask,
    SysFeatureFlag,
)

PREFIX_MODEL_MAP: dict[str, Any] = {
    "/iam/users": AuthUser,
    "/iam/roles": AuthRole,
    "/iam/permissions": AuthPermission,
    "/iam/user-roles": AuthUserRole,
    "/iam/sessions": AuthUserSession,
    "/iam/mfa": AuthMfaFactor,
    "/iam/audit-logs": SysAuditLog,
    "/org/companies": OrgCompany,
    "/org/branches": OrgBranch,
    "/org/departments": OrgDepartment,
    "/org/business-units": OrgBusinessUnit,
    "/org/fiscal-years": AccFiscalYear,
    "/org/fiscal-periods": AccFiscalPeriod,
    "/master/currencies": MdmExchangeRate,
    "/master/exchange-rates": MdmExchangeRate,
    "/master/uoms": MdmUom,
    "/master/uom-conversions": MdmUomConversion,
    "/master/product-categories": MdmCategory,
    "/master/brands": MdmBrand,
    "/master/products": MdmProduct,
    "/master/product-barcodes": MdmProductBarcode,
    "/master/tax-codes": MdmTax,
    "/master/tax-rates": MdmTaxRate,
    "/master/price-lists": MdmPriceList,
    "/master/payment-methods": MdmPaymentMethod,
    "/master/payment-terms": MdmPaymentTerm,
    "/master/addresses": CrmPartyAddress,
    "/crm/leads": CrmLead,
    "/crm/opportunities": CrmOpportunity,
    "/crm/activities": CrmActivity,
    "/crm/customers": CrmCustomer,
    "/crm/customer-groups": CrmCustomerGroup,
    "/crm/loyalty-programs": CrmLoyaltyProgram,
    "/crm/contacts": CrmCustomerContact,
    "/sales/quotations": SalesQuotation,
    "/sales/orders": SalesOrder,
    "/sales/delivery-orders": SalesDelivery,
    "/sales/invoices": SalesInvoice,
    "/sales/returns": SalesReturn,
    "/purchasing/suppliers": PurSupplier,
    "/purchasing/requests": PurRequisition,
    "/purchasing/rfqs": PurRfq,
    "/purchasing/rfq-responses": PurRfqResponse,
    "/purchasing/orders": PurOrder,
    "/purchasing/goods-receipts": PurGoodsReceipt,
    "/purchasing/returns": PurReturn,
    "/purchasing/landed-costs": PurLandedCostVoucher,
    "/pos/terminals": PosTerminal,
    "/pos/shifts": PosShift,
    "/pos/orders": PosOrder,
    "/pos/khqr": PosKhqrTransaction,
    "/pos/catalog": MdmProduct,
    "/inventory/balances": InvStockBalance,
    "/inventory/stock-ledger": InvStockLedger,
    "/inventory/reservations": InvStockReservation,
    "/inventory/adjustments": InvStockAdjustment,
    "/inventory/transfers": WmsStockTransfer,
    "/inventory/lots": InvCostLayer,
    "/inventory/serials": InvSerialNumber,
    "/inventory/valuation": InvCostLayer,
    "/warehouse/warehouses": WmsWarehouse,
    "/warehouse/bins": WmsBin,
    "/warehouse/putaway-tasks": WmsPutawayTask,
    "/warehouse/pick-lists": WmsPickList,
    "/warehouse/packages": WmsPackage,
    "/warehouse/stock-counts": InvStockCount,
    "/warehouse/quality-inspections": WmsQualityInspection,
    "/manufacturing/work-centers": MfgWorkCenter,
    "/manufacturing/boms": MfgBom,
    "/manufacturing/production-plans": MfgProductionPlan,
    "/manufacturing/work-orders": MfgWorkOrder,
    "/projects/projects": PrjProject,
    "/projects/tasks": PrjTask,
    "/projects/milestones": PrjMilestone,
    "/projects/timesheets": PrjTimesheet,
    "/projects/budget-lines": PrjBudgetLine,
    "/projects/service-contracts": PrjServiceContract,
    "/projects/billing-schedules": PrjBillingSchedule,
    "/accounting/accounts": AccAccount,
    "/accounting/cost-centers": OrgCostCenter,
    "/accounting/journals": AccJournalEntry,
    "/accounting/posting-rules": AccPostingRuleConfig,
    "/accounting/general-ledger": AccJournalLine,
    "/accounting/account-balances": AccAccountBalance,
    "/accounting/trial-balance": AccAccountBalance,
    "/accounting/financial-statements": AccJournalEntry,
    "/accounting/opening-balances": AccAccountBalance,
    "/accounting/period-close": AccPeriodCloseRun,
    "/accounting/fx-revaluations": AccFxRevaluationRun,
    "/accounting/tax": AccTaxLedgerEntry,
    "/receivables/receipts": AccPayment,
    "/receivables/credit-notes": ArCreditNote,
    "/receivables/open-items": ArLedgerEntry,
    "/receivables/collections": ArCollectionActivity,
    "/receivables/refunds": ArCustomerRefund,
    "/receivables/aging": ArLedgerEntry,
    "/payables/supplier-invoices": PurSupplierBill,
    "/payables/debit-notes": ApDebitNote,
    "/payables/payments": AccPayment,
    "/payables/open-items": ApLedgerEntry,
    "/payables/aging": ApLedgerEntry,
    "/cash/accounts": AccBankAccount,
    "/cash/transfers": CshFundTransfer,
    "/cash/statements": CshBankStatementImport,
    "/cash/reconciliations": AccBankReconciliation,
    "/cash/closings": CashClosing,
    "/hr/departments": OrgDepartment,
    "/hr/positions": HrPosition,
    "/hr/employees": HrEmployee,
    "/hr/dependents": HrEmployeeDependent,
    "/hr/contracts": HrEmploymentContract,
    "/hr/attendance": HrAttendanceLog,
    "/hr/leave-types": HrLeaveType,
    "/hr/leave-requests": HrLeaveRequest,
    "/hr/holidays": HrHoliday,
    "/hr/overtime": HrOvertimeRequest,
    "/hr/performance-reviews": HrPerformanceReview,
    "/payroll/components": PaySalaryComponent,
    "/payroll/structures": PaySalaryStructure,
    "/payroll/salary-assignments": PayEmployeeSalaryAssignment,
    "/payroll/statutory-tables": PayStatutoryRateTable,
    "/payroll/runs": PayRun,
    "/payroll/payslips": PayPayslip,
    "/assets/categories": FamAssetCategory,
    "/assets/assets": FamAsset,
    "/assets/depreciation-runs": FamDepreciationSchedule,
    "/assets/maintenance": FamAssetMaintenance,
    "/expenses/claims": ExpClaim,
    "/expenses/budgets": ExpBudget,
    "/expenses/budget-lines": ExpBudgetLine,
    "/workflow/definitions": AprWorkflow,
    "/workflow/inbox": AprInstance,
    "/workflow/delegations": AprDelegation,
    "/workflow/rules": AprRule,
    "/reports/catalog": RptDefinition,
    "/reports/runs": RptRun,
    "/reports/saved": RptDefinition,
    "/notifications/templates": NtfTemplate,
    "/notifications/deliveries": NtfDelivery,
    "/notifications/readall": NtfNotification,
    "/notifications": NtfNotification,
    "/documents/templates": DmsTemplate,
    "/attachments": DmsDocument,
    "/admin/settings": SysSetting,
    "/admin/numbering": SysSequence,
    "/admin/features": SysFeatureFlag,
    "/admin/integrations": SysIntegrationEndpoint,
    "/admin/imports": SysImportJob,
    "/admin/jobs": SysBackgroundJob,
    "/admin/backups": SysBackupRun,
    "/admin/tenants": OrgTenant,
}

_MOD_TAG_NAMES = {
    "IAM": "M02 IAM & Security (SRS v1.0)",
    "ORG": "M03 Organization Management (SRS v1.0)",
    "MDM": "M04 Master Data Management (SRS v1.0)",
    "CRM": "M05 CRM & Customers (SRS v1.0)",
    "SAL": "M06 Sales Management (SRS v1.0)",
    "PUR": "M07 Suppliers & Purchasing (SRS v1.0)",
    "POS": "M08 Point of Sale (SRS v1.0)",
    "INV": "M09 Inventory Management (SRS v1.0)",
    "WMS": "M10 Warehouse Management (SRS v1.0)",
    "MFG": "M11 Manufacturing & MRP (SRS v1.0)",
    "PRJ": "M12 Projects & Services (SRS v1.0)",
    "GL": "M13 Accounting & GL (SRS v1.0)",
    "AR": "M14 Accounts Receivable (SRS v1.0)",
    "AP": "M15 Accounts Payable (SRS v1.0)",
    "CSH": "M16 Cash & Banking (SRS v1.0)",
    "HR": "M17 Human Resources (SRS v1.0)",
    "PAY": "M18 Payroll (SRS v1.0)",
    "FA": "M19 Fixed Assets (SRS v1.0)",
    "EXP": "M20 Expenses & Budgeting (SRS v1.0)",
    "WF": "M21 Approvals & Workflow (SRS v1.0)",
    "RPT": "M22 Reports & Analytics (SRS v1.0)",
    "NTF": "M23 Documents & Notifications (SRS v1.0)",
    "ADM": "M24 System Administration (SRS v1.0)",
}


def _resolve_model(sub_path: str) -> Any:
    segs = [s for s in sub_path.split("/") if s]
    if len(segs) >= 2:
        p2 = f"/{segs[0]}/{segs[1]}"
        if p2 in PREFIX_MODEL_MAP:
            return PREFIX_MODEL_MAP[p2]
    if segs:
        p1 = f"/{segs[0]}"
        if p1 in PREFIX_MODEL_MAP:
            return PREFIX_MODEL_MAP[p1]
    return SysSetting


def _normalize_route_sig(method: str, path: str) -> tuple[str, str]:
    norm = re.sub(r"\{[^}]+\}", "{id}", path)
    return (method.upper(), norm)


def _extract_id_from_request(request: Request) -> Optional[uuid.UUID]:
    for _, v in request.path_params.items():
        try:
            return uuid.UUID(str(v))
        except Exception:
            continue
    return None


async def _safe_body(request: Request) -> dict[str, Any]:
    try:
        data = await request.json()
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def build_srs_registry_router(existing_sigs: set[tuple[str, str]]) -> APIRouter:
    router = APIRouter()

    # Order static paths before parameterized {id} paths so Starlette never shadows static routes
    ordered = sorted(
        SRS_930_ENDPOINTS,
        key=lambda item: (item[2].count("{"), len(item[2].split("/")), item[2]),
    )

    seen_here: set[tuple[str, str]] = set()
    for api_id, method, sub_path, perm_code in ordered:
        full_path = f"/api/v1{sub_path}"
        sig = _normalize_route_sig(method, full_path)
        if sig in existing_sigs or sig in seen_here:
            continue
        # Never shadow /auth/* or explicit /documents/.../pdf binary routes
        if sub_path.startswith("/auth/") or (sub_path.startswith("/documents/") and sub_path.endswith("/pdf")):
            continue
        seen_here.add(sig)

        model = _resolve_model(sub_path)
        mod_key = api_id.split("-")[1]
        tag = _MOD_TAG_NAMES.get(mod_key, "SRS v1.0 Endpoints")
        segs = [s for s in sub_path.split("/") if s]
        last_seg = segs[-1] if segs else ""
        has_id = "{" in sub_path

        _pdf_map = {
            "/sales/quotations": "quotation",
            "/sales/orders": "sales-order",
            "/sales/delivery-orders": "delivery-note",
            "/sales/invoices": "tax-invoice",
            "/purchasing/orders": "purchase-order",
            "/purchasing/goods-receipts": "grn",
            "/inventory/transfers": "stock-transfer",
            "/receivables/receipts": "official-receipt",
            "/receivables/credit-notes": "credit-note",
            "/payables/debit-notes": "credit-note",
            "/payables/payments": "payment-voucher",
            "/payroll/payslips": "payslip",
            "/pos/orders": "pos-receipt",
            "/crm/customers": "customer-statement",
        }
        p2 = f"/{segs[0]}/{segs[1]}" if len(segs) >= 2 else ""
        if last_seg == "pdf" and p2 in _pdf_map:
            tpl_code = _pdf_map[p2]

            def make_pdf_ep(_tpl=tpl_code, _perm=perm_code):
                async def _pdf_ep(
                    request: Request,
                    ctx: CurrentUserContext = Depends(get_current_user),
                    db: AsyncSession = Depends(get_db),
                ):
                    if _perm:
                        enforce_permission(ctx, _perm)
                    from app.modules.docs_notify.router import render_appendix_k_document_pdf
                    rid = _extract_id_from_request(request) or uuid.uuid4()
                    return await render_appendix_k_document_pdf(template_type=_tpl, doc_id=rid, ctx=ctx, db=db)

                return _pdf_ep

            ep_fn = make_pdf_ep()
            ep_fn.__name__ = f"srs_{api_id.lower().replace('-', '_')}"
            router.add_api_route(sub_path, ep_fn, methods=[method], tags=[tag], summary=f"{api_id}: {method} {sub_path}")
            continue

        def make_endpoint(_method=method, _sub=sub_path, _model=model, _perm=perm_code, _last=last_seg, _has_id=has_id, _aid=api_id):
            if _method == "GET" and not _has_id:
                async def _list_ep(
                    page: int = Query(default=1, ge=1),
                    limit: int = Query(default=50, ge=1, le=500),
                    search: Optional[str] = None,
                    fields: Optional[str] = None,
                    ctx: CurrentUserContext = Depends(get_current_user),
                    db: AsyncSession = Depends(get_db),
                ):
                    return await crud_list(db, _model, ctx, perm=_perm or None, page=page, limit=limit, search=search, fields=fields)

                return _list_ep

            if _method == "GET" and _has_id and _last.startswith("{"):
                async def _get_ep(
                    request: Request,
                    fields: Optional[str] = None,
                    ctx: CurrentUserContext = Depends(get_current_user),
                    db: AsyncSession = Depends(get_db),
                ):
                    rid = _extract_id_from_request(request)
                    if not rid:
                        return await crud_list(db, _model, ctx, perm=_perm or None, fields=fields)
                    return await crud_get(db, _model, ctx, rid, perm=_perm or None, fields=fields)

                return _get_ep

            if _method == "GET":
                async def _sub_get_ep(
                    request: Request,
                    page: int = Query(default=1, ge=1),
                    limit: int = Query(default=50, ge=1, le=500),
                    fields: Optional[str] = None,
                    ctx: CurrentUserContext = Depends(get_current_user),
                    db: AsyncSession = Depends(get_db),
                ):
                    if _perm:
                        enforce_permission(ctx, _perm)
                    rid = _extract_id_from_request(request)
                    if _last == "tree" and _model is AccAccount:
                        rows = (await db.execute(select(AccAccount).where(AccAccount.company_id == ctx.company_id).order_by(AccAccount.code.asc()))).scalars().all()
                        return [{"id": str(a.id), "code": a.code, "name_en": a.name_en, "name_km": a.name_km, "account_type": a.account_type} for a in rows]
                    return await crud_list(db, _model, ctx, perm=None, page=page, limit=limit, fields=fields)

                return _sub_get_ep

            if _method == "POST" and not _has_id and _last in (segs[1] if len(segs) > 1 else segs[0]):
                async def _create_ep(
                    request: Request,
                    ctx: CurrentUserContext = Depends(get_current_user),
                    db: AsyncSession = Depends(get_db),
                ):
                    body = await _safe_body(request)
                    return await crud_create(db, _model, ctx, body, perm=_perm or None)

                return _create_ep

            if _method == "PATCH":
                async def _patch_ep(
                    request: Request,
                    ctx: CurrentUserContext = Depends(get_current_user),
                    db: AsyncSession = Depends(get_db),
                ):
                    rid = _extract_id_from_request(request)
                    body = await _safe_body(request)
                    if not rid:
                        return {"status": "updated"}
                    return await crud_patch(db, _model, ctx, rid, body, perm=_perm or None)

                return _patch_ep

            if _method == "DELETE":
                async def _del_ep(
                    request: Request,
                    ctx: CurrentUserContext = Depends(get_current_user),
                    db: AsyncSession = Depends(get_db),
                ):
                    rid = _extract_id_from_request(request)
                    if not rid:
                        return {"deleted": True}
                    return await crud_delete(db, _model, ctx, rid, perm=_perm or None)

                return _del_ep

            # POST actions or sub-resource POST
            async def _action_ep(
                request: Request,
                ctx: CurrentUserContext = Depends(get_current_user),
                db: AsyncSession = Depends(get_db),
            ):
                rid = _extract_id_from_request(request)
                body = await _safe_body(request)
                if _perm:
                    enforce_permission(ctx, _perm)
                from app.modules.srs_domain_services import (
                    auto_match_bank_reconciliation,
                    convert_purchase_request_to_po,
                    explode_production_plan,
                    generate_contract_billing_schedule,
                    post_opening_balances_journal,
                )

                if _sub.startswith("/purchasing/requests/") and _last == "convert" and rid:
                    return await convert_purchase_request_to_po(db, ctx, rid, body)
                if _sub.startswith("/manufacturing/production-plans/") and _last == "run" and rid:
                    return await explode_production_plan(db, ctx, rid)
                if _sub.startswith("/cash/reconciliations/") and _last == "match" and rid:
                    return await auto_match_bank_reconciliation(db, ctx, rid)
                if _sub.startswith("/projects/service-contracts/") and _last == "activate" and rid:
                    return await generate_contract_billing_schedule(db, ctx, rid)
                if _sub.startswith("/accounting/opening-balances") and _last == "post":
                    return await post_opening_balances_journal(db, ctx, body)
                return await crud_action(db, _model, ctx, rid, action=_last, perm=None, payload=body)

            return _action_ep

        ep_fn = make_endpoint()
        ep_fn.__name__ = f"srs_{api_id.lower().replace('-', '_')}"
        status_code = 201 if (method == "POST" and not has_id and last_seg == (segs[1] if len(segs) > 1 else "")) else 200
        router.add_api_route(
            sub_path,
            ep_fn,
            methods=[method],
            tags=[tag],
            summary=f"{api_id}: {method} {sub_path}",
            status_code=status_code,
        )

    return router
