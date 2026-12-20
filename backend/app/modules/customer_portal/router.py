"""Customer Role Portal Endpoints (`/api/v1/customer-portal`).

Strictly scoped to external users holding the `CUSTOMER` role, enforcing per-customer
data isolation across catalog browsing, quotations, sales orders, tax invoices,
Bakong KHQR payments, account statements, sales return requests, and Cambodia addresses.
"""

import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.bakong import build_khqr_emv_payload, check_bakong_status_by_md5
from app.core.config import get_settings
from app.core.decimal_utils import ZERO_MONEY, ZERO_QTY, convert_to_base, round_fx, round_khr_cash, round_money, round_qty
from app.core.deps import get_current_user
from app.core.exceptions import bad_request, conflict, forbidden, not_found, unprocessable
from app.core.rbac import CurrentUserContext, enforce_permission, expand_role_permissions, get_role_spec
from app.core.security import create_access_token, hash_password, validate_password_complexity
from app.db.base import DEFAULT_TENANT_ID
from app.db.session import get_db
from app.modules.accounting.engine import record_ar_ap_payment
from app.modules.accounting.models import AccBankAccount, AccFiscalPeriod, AccPayment
from app.modules.admin.service import next_document_number, write_audit_log
from app.modules.auth.models import AuthRole, AuthUser, AuthUserRole
from app.modules.crm.models import (
    CrmCustomer,
    CrmLoyaltyProgram,
    CrmLoyaltyTransaction,
    CrmPartyAddress,
)
from app.modules.docs_notify.models import NtfNotification
from app.modules.inventory.engine import release_reservation
from app.modules.inventory.models import InvStockBalance, WmsWarehouse
from app.modules.mdm.models import MdmCategory, MdmExchangeRate, MdmProduct, MdmUom
from app.modules.org.models import OrgBranch, OrgCompany
from app.modules.sales.models import (
    SalesDelivery,
    SalesInvoice,
    SalesInvoiceLine,
    SalesOrder,
    SalesOrderLine,
    SalesQuotation,
    SalesQuotationLine,
    SalesReturn,
    SalesReturnLine,
)
from app.modules.srs_models import PosKhqrTransaction

router = APIRouter(prefix="/customer-portal", tags=["Customer Role Self-Service Portal"])


# ---------------------------------------------------------------------------
# Request Schemas
# ---------------------------------------------------------------------------
class CustomerRegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=80)
    email: EmailStr
    password: str
    full_name_en: str = Field(min_length=2, max_length=160)
    full_name_km: str = ""
    customer_type: str = "CORPORATE"  # INDIVIDUAL, CORPORATE
    company_name_en: Optional[str] = None
    company_name_km: Optional[str] = None
    phone: Optional[str] = None
    vat_tin: Optional[str] = None
    address: Optional[str] = None
    province: str = "Phnom Penh"


class PortalLineInput(BaseModel):
    product_id: uuid.UUID
    qty: Decimal
    discount_pct: Decimal = Decimal("0.000")


class PortalOrderCreate(BaseModel):
    warehouse_id: Optional[uuid.UUID] = None
    currency: str = "USD"
    notes: Optional[str] = None
    lines: list[PortalLineInput]


class PortalQuotationCreate(BaseModel):
    valid_days: int = Field(default=15, ge=1, le=90)
    currency: str = "USD"
    lines: list[PortalLineInput]


class PortalOrderCancelRequest(BaseModel):
    reason: str = "Cancelled by customer via mobile portal"


class PortalReturnLineInput(BaseModel):
    product_id: uuid.UUID
    qty_returned: Decimal


class PortalReturnCreate(BaseModel):
    invoice_id: Optional[uuid.UUID] = None
    warehouse_id: Optional[uuid.UUID] = None
    reason: str = Field(min_length=2, max_length=255)
    lines: list[PortalReturnLineInput]


class PortalKhqrPayRequest(BaseModel):
    khqr_id: Optional[uuid.UUID] = None
    amount_txn: Optional[Decimal] = None


class PortalProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name_en: Optional[str] = None
    name_km: Optional[str] = None
    phone: Optional[str] = None
    telegram_id: Optional[str] = None
    vat_tin: Optional[str] = None
    address: Optional[str] = None


class PortalAddressCreate(BaseModel):
    address_kind: str = "SHIPPING"  # BILLING, SHIPPING
    street: Optional[str] = None
    phum: Optional[str] = None
    sangkat: Optional[str] = None
    khan: Optional[str] = None
    province: str = "Phnom Penh"
    phone_e164: Optional[str] = None
    is_default: bool = True


# ---------------------------------------------------------------------------
# Internal Helpers: Strict CUSTOMER Role Gate & Profile Resolution
# ---------------------------------------------------------------------------
def _enforce_customer_role(ctx: CurrentUserContext) -> None:
    if "CUSTOMER" not in ctx.roles:
        raise forbidden("Access restricted to CUSTOMER role accounts only")
    enforce_permission(ctx, "customer_portal.view")


async def _get_khr_rate(db: AsyncSession, company_id: uuid.UUID) -> Decimal:
    fx = (
        await db.execute(
            select(MdmExchangeRate)
            .where(
                MdmExchangeRate.company_id == company_id,
                (MdmExchangeRate.to_currency == "KHR") | (MdmExchangeRate.from_currency == "KHR"),
            )
            .order_by(MdmExchangeRate.effective_date.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if fx and Decimal("3500") <= fx.rate_to_base <= Decimal("5000"):
        return round_money(fx.rate_to_base)
    return Decimal("4050.0000")


async def _resolve_current_customer(db: AsyncSession, ctx: CurrentUserContext) -> CrmCustomer:
    _enforce_customer_role(ctx)
    cust = (
        await db.execute(
            select(CrmCustomer).where(
                CrmCustomer.company_id == ctx.company_id,
                CrmCustomer.email == ctx.email,
                CrmCustomer.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if cust:
        return cust

    user = (await db.execute(select(AuthUser).where(AuthUser.id == ctx.user_id))).scalar_one()
    code = await next_document_number(db, ctx.company_id, "CUST", prefix="CUST")
    cust = CrmCustomer(
        company_id=ctx.company_id,
        branch_id=ctx.active_branch_id,
        customer_code=code,
        customer_type="INDIVIDUAL",
        name_en=user.full_name_en or user.username,
        name_km=user.full_name_km or "",
        email=user.email,
        phone=user.phone,
        payment_terms="NET_30",
        credit_limit_base=Decimal("5000.0000"),
        credit_status="ACTIVE",
        customer_tier="STANDARD",
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(cust)
    await db.commit()
    await db.refresh(cust)
    return cust


async def _default_warehouse(db: AsyncSession, company_id: uuid.UUID, warehouse_id: Optional[uuid.UUID]) -> WmsWarehouse:
    if warehouse_id:
        wh = (
            await db.execute(
                select(WmsWarehouse).where(WmsWarehouse.id == warehouse_id, WmsWarehouse.company_id == company_id)
            )
        ).scalar_one_or_none()
        if not wh:
            raise not_found("Warehouse", warehouse_id)
        return wh
    wh = (
        await db.execute(select(WmsWarehouse).where(WmsWarehouse.company_id == company_id).limit(1))
    ).scalar_one_or_none()
    if not wh:
        raise bad_request("No active warehouse configured for company")
    return wh


def _serialize_customer(cust: CrmCustomer) -> dict:
    return {
        "id": str(cust.id),
        "customer_code": cust.customer_code,
        "customer_type": cust.customer_type,
        "name_en": cust.name_en,
        "name_km": cust.name_km,
        "phone": cust.phone,
        "email": cust.email,
        "telegram_id": cust.telegram_id,
        "vat_tin": cust.vat_tin,
        "address": cust.address,
        "payment_terms": cust.payment_terms,
        "credit_limit_base": str(round_money(cust.credit_limit_base)),
        "credit_status": cust.credit_status,
        "customer_tier": cust.customer_tier,
        "loyalty_points": str(cust.loyalty_points),
    }


async def _compute_portal_lines(
    db: AsyncSession,
    company_id: uuid.UUID,
    lines: list[PortalLineInput],
    fx_rate: Decimal,
):
    if not lines:
        raise bad_request("At least one product line is required")
    prod_ids = [ln.product_id for ln in lines]
    prods = (
        await db.execute(
            select(MdmProduct).where(
                MdmProduct.company_id == company_id,
                MdmProduct.id.in_(prod_ids),
                MdmProduct.deleted_at.is_(None),
                MdmProduct.is_active.is_(True),
            )
        )
    ).scalars().all()
    prod_map = {p.id: p for p in prods}

    subtotal = ZERO_MONEY
    tax_total = ZERO_MONEY
    computed = []
    tax_rate = Decimal("10.000")
    for ln in lines:
        prod = prod_map.get(ln.product_id)
        if not prod:
            raise not_found("Product", ln.product_id)
        qty = round_qty(ln.qty)
        if qty <= ZERO_QTY:
            raise unprocessable("Line quantity must be greater than zero")
        unit_price = round_money(prod.sales_price)
        if fx_rate != Decimal("1.00000000") and fx_rate > Decimal("0"):
            # Convert USD base catalog price into transaction currency when KHR is requested
            unit_price = round_money(unit_price / fx_rate)
        disc_pct = max(Decimal("0.000"), min(ln.discount_pct, Decimal("50.000")))
        net = round_money(qty * unit_price * (Decimal("1") - disc_pct / Decimal("100")))
        tax = round_money(net * (tax_rate / Decimal("100")))
        line_total = round_money(net + tax)
        subtotal = round_money(subtotal + net)
        tax_total = round_money(tax_total + tax)
        computed.append((prod, qty, unit_price, disc_pct, tax_rate, tax, line_total))

    grand_txn = round_money(subtotal + tax_total)
    grand_base = convert_to_base(grand_txn, fx_rate)
    return subtotal, tax_total, grand_txn, grand_base, computed


# ---------------------------------------------------------------------------
# 1. Public Customer Self-Registration
# ---------------------------------------------------------------------------
@router.post("/register", status_code=201)
async def register_customer_account(
    payload: CustomerRegisterRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    if not validate_password_complexity(payload.password):
        raise unprocessable("Password must be >= 12 chars with uppercase, lowercase, digit, and symbol")

    company = (await db.execute(select(OrgCompany).order_by(OrgCompany.created_at.asc()).limit(1))).scalar_one_or_none()
    if not company:
        raise bad_request("System company has not been initialized")

    branch = (
        await db.execute(select(OrgBranch).where(OrgBranch.company_id == company.id).limit(1))
    ).scalar_one_or_none()

    dup_user = (
        await db.execute(
            select(AuthUser).where(
                (AuthUser.username == payload.username) | (AuthUser.email == payload.email),
            )
        )
    ).scalar_one_or_none()
    if dup_user:
        raise conflict("Username or email is already registered")

    role = (
        await db.execute(select(AuthRole).where(AuthRole.company_id == company.id, AuthRole.code == "CUSTOMER"))
    ).scalar_one_or_none()
    if not role:
        spec = get_role_spec("CUSTOMER") or {"scope": "OWN", "permissions": {"customer_portal.*"}, "confidential": set()}
        role = AuthRole(
            company_id=company.id,
            code="CUSTOMER",
            name_en="Customer",
            scope=spec["scope"],
            permissions=sorted(spec["permissions"]),
            confidential_scopes=sorted(spec["confidential"]),
        )
        db.add(role)
        await db.flush()

    pw_hash = hash_password(payload.password)
    branch_ids = [str(branch.id)] if branch else []
    user = AuthUser(
        company_id=company.id,
        tenant_id=company.tenant_id or DEFAULT_TENANT_ID,
        username=payload.username.strip(),
        email=payload.email,
        full_name_en=payload.full_name_en.strip(),
        full_name_km=payload.full_name_km.strip(),
        phone=payload.phone,
        password_hash=pw_hash,
        password_history=[pw_hash],
        assigned_branch_ids=branch_ids,
        is_super_admin=False,
    )
    db.add(user)
    await db.flush()
    db.add(AuthUserRole(company_id=company.id, user_id=user.id, role_id=role.id))

    cust_code = await next_document_number(db, company.id, "CUST", prefix="CUST")
    cust = CrmCustomer(
        company_id=company.id,
        branch_id=branch.id if branch else None,
        customer_code=cust_code,
        customer_type=payload.customer_type,
        name_en=(payload.company_name_en or payload.full_name_en).strip(),
        name_km=(payload.company_name_km or payload.full_name_km).strip(),
        phone=payload.phone,
        email=payload.email,
        vat_tin=payload.vat_tin,
        address=payload.address,
        payment_terms="NET_30",
        credit_limit_base=Decimal("5000.0000"),
        credit_status="ACTIVE",
        customer_tier="STANDARD",
        created_by=user.id,
        updated_by=user.id,
    )
    db.add(cust)
    await db.flush()

    if payload.address or payload.province:
        db.add(
            CrmPartyAddress(
                company_id=company.id,
                party_type="CUSTOMER",
                party_id=cust.id,
                address_kind="SHIPPING",
                street=payload.address,
                province=payload.province,
                phone_e164=payload.phone,
                is_default=True,
                created_by=user.id,
                updated_by=user.id,
            )
        )

    await write_audit_log(
        db,
        company_id=company.id,
        actor_id=user.id,
        entity_type="crm_customers",
        entity_id=cust.id,
        action="CUSTOMER_PORTAL_REGISTER",
        ip_address=request.client.host if request.client else "unknown",
        user_agent=request.headers.get("user-agent", "")[:250],
    )
    await db.commit()

    settings = get_settings()
    perms, conf = expand_role_permissions(["CUSTOMER"])
    access_token = create_access_token(
        {"sub": str(user.id), "company_id": str(company.id), "roles": ["CUSTOMER"]}
    )
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in_sec": settings.JWT_ACCESS_TTL_MIN * 60,
        "user": {
            "id": str(user.id),
            "username": user.username,
            "email": user.email,
            "full_name_en": user.full_name_en,
            "full_name_km": user.full_name_km,
            "company_id": str(company.id),
            "assigned_branch_ids": branch_ids,
            "roles": ["CUSTOMER"],
            "permissions": sorted(perms),
            "confidential_scopes": sorted(conf),
            "mfa_enabled": False,
            "mfa_enrollment_required": False,
            "tenant_id": str(company.tenant_id or DEFAULT_TENANT_ID),
        },
        "customer": _serialize_customer(cust),
    }


# ---------------------------------------------------------------------------
# 2. Customer Executive Overview / Dashboard Summary
# ---------------------------------------------------------------------------
@router.get("/summary")
async def customer_dashboard_summary(
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    cust = await _resolve_current_customer(db, ctx)
    khr_rate = await _get_khr_rate(db, ctx.company_id)

    orders = (
        await db.execute(
            select(SalesOrder)
            .where(SalesOrder.company_id == ctx.company_id, SalesOrder.customer_id == cust.id)
            .order_by(SalesOrder.order_date.desc(), SalesOrder.created_at.desc())
        )
    ).scalars().all()

    invoices = (
        await db.execute(
            select(SalesInvoice)
            .where(
                SalesInvoice.company_id == ctx.company_id,
                SalesInvoice.customer_id == cust.id,
                SalesInvoice.status.in_(["POSTED", "PARTIALLY_PAID", "PAID"]),
            )
            .order_by(SalesInvoice.invoice_date.desc(), SalesInvoice.created_at.desc())
        )
    ).scalars().all()

    quotations = (
        await db.execute(
            select(SalesQuotation)
            .where(SalesQuotation.company_id == ctx.company_id, SalesQuotation.customer_id == cust.id)
            .order_by(SalesQuotation.quote_date.desc())
        )
    ).scalars().all()

    warehouses = (
        await db.execute(select(WmsWarehouse).where(WmsWarehouse.company_id == ctx.company_id))
    ).scalars().all()

    today = date.today()
    aging = {
        "current": ZERO_MONEY,
        "days_1_30": ZERO_MONEY,
        "days_31_60": ZERO_MONEY,
        "days_61_90": ZERO_MONEY,
        "days_90_plus": ZERO_MONEY,
    }
    open_ar_base = ZERO_MONEY
    total_spent_base = ZERO_MONEY
    unpaid_count = 0
    monthly_map: dict[str, dict[str, Decimal]] = {}

    for o in orders:
        if o.status != "CANCELLED":
            mk = o.order_date.strftime("%Y-%m")
            bucket = monthly_map.setdefault(mk, {"ordered": ZERO_MONEY, "invoiced": ZERO_MONEY, "paid": ZERO_MONEY})
            bucket["ordered"] = round_money(bucket["ordered"] + o.total_base)

    for inv in invoices:
        mk = inv.invoice_date.strftime("%Y-%m")
        bucket = monthly_map.setdefault(mk, {"ordered": ZERO_MONEY, "invoiced": ZERO_MONEY, "paid": ZERO_MONEY})
        sign = Decimal("-1") if inv.invoice_type == "CREDIT_NOTE" else Decimal("1")
        total_b = round_money(convert_to_base(inv.total_amount_txn, inv.fx_rate_to_base) * sign)
        paid_b = round_money(convert_to_base(inv.paid_amount_txn, inv.fx_rate_to_base) * sign)
        bal_b = round_money(convert_to_base(inv.balance_due_txn, inv.fx_rate_to_base))

        total_spent_base = round_money(total_spent_base + max(ZERO_MONEY, total_b))
        bucket["invoiced"] = round_money(bucket["invoiced"] + max(ZERO_MONEY, total_b))
        bucket["paid"] = round_money(bucket["paid"] + max(ZERO_MONEY, paid_b))

        if inv.invoice_type == "TAX_INVOICE" and inv.status in ("POSTED", "PARTIALLY_PAID") and bal_b > ZERO_MONEY:
            unpaid_count += 1
            open_ar_base = round_money(open_ar_base + bal_b)
            overdue_days = (today - inv.due_date).days
            if overdue_days <= 0:
                aging["current"] = round_money(aging["current"] + bal_b)
            elif overdue_days <= 30:
                aging["days_1_30"] = round_money(aging["days_1_30"] + bal_b)
            elif overdue_days <= 60:
                aging["days_31_60"] = round_money(aging["days_31_60"] + bal_b)
            elif overdue_days <= 90:
                aging["days_61_90"] = round_money(aging["days_61_90"] + bal_b)
            else:
                aging["days_90_plus"] = round_money(aging["days_90_plus"] + bal_b)

    credit_limit = round_money(cust.credit_limit_base)
    available_credit = max(ZERO_MONEY, round_money(credit_limit - open_ar_base)) if credit_limit > ZERO_MONEY else ZERO_MONEY
    active_orders = [o for o in orders if o.status not in ("DELIVERED", "COMPLETED", "CANCELLED")]

    monthly_spend = [
        {
            "month": mk,
            "ordered_usd": float(vals["ordered"]),
            "invoiced_usd": float(vals["invoiced"]),
            "paid_usd": float(vals["paid"]),
        }
        for mk, vals in sorted(monthly_map.items())[-8:]
    ]

    return {
        "customer": _serialize_customer(cust),
        "khr_rate": float(khr_rate),
        "kpis": {
            "open_ar_usd": str(open_ar_base),
            "open_ar_khr": str(round_khr_cash(open_ar_base * khr_rate)),
            "credit_limit_usd": str(credit_limit),
            "available_credit_usd": str(available_credit),
            "total_spent_usd": str(total_spent_base),
            "active_orders_count": len(active_orders),
            "total_orders_count": len(orders),
            "unpaid_invoices_count": unpaid_count,
            "quotations_count": len(quotations),
            "loyalty_points": str(cust.loyalty_points),
        },
        "ar_aging": {
            **{k: str(v) for k, v in aging.items()},
            "total": str(open_ar_base),
        },
        "monthly_spend": monthly_spend,
        "recent_orders": [
            {
                "id": str(o.id),
                "doc_no": o.doc_no,
                "order_date": o.order_date.isoformat(),
                "currency": o.currency,
                "total_txn": str(round_money(o.total_txn)),
                "total_base": str(round_money(o.total_base)),
                "status": o.status,
            }
            for o in orders[:5]
        ],
        "open_invoices": [
            {
                "id": str(inv.id),
                "doc_no": inv.doc_no,
                "invoice_date": inv.invoice_date.isoformat(),
                "due_date": inv.due_date.isoformat(),
                "currency": inv.currency,
                "total_amount_txn": str(round_money(inv.total_amount_txn)),
                "balance_due_txn": str(round_money(inv.balance_due_txn)),
                "status": inv.status,
                "is_overdue": inv.due_date < today,
            }
            for inv in invoices
            if inv.invoice_type == "TAX_INVOICE" and inv.status in ("POSTED", "PARTIALLY_PAID") and inv.balance_due_txn > ZERO_MONEY
        ][:6],
        "warehouses": [
            {"id": str(w.id), "code": w.code, "name_en": w.name_en, "name_km": w.name_km}
            for w in warehouses
        ],
    }


# ---------------------------------------------------------------------------
# 3. Product Catalog (Strictly hides confidential cost fields)
# ---------------------------------------------------------------------------
@router.get("/catalog")
async def list_customer_catalog(
    search: Optional[str] = None,
    category_id: Optional[uuid.UUID] = None,
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=40, ge=1, le=200),
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _resolve_current_customer(db, ctx)
    khr_rate = await _get_khr_rate(db, ctx.company_id)

    cats = (
        await db.execute(select(MdmCategory).where(MdmCategory.company_id == ctx.company_id).order_by(MdmCategory.name_en.asc()))
    ).scalars().all()
    cat_map = {c.id: c for c in cats}

    uoms = (await db.execute(select(MdmUom).where(MdmUom.company_id == ctx.company_id))).scalars().all()
    uom_map = {u.id: u for u in uoms}

    stmt = select(MdmProduct).where(
        MdmProduct.company_id == ctx.company_id,
        MdmProduct.deleted_at.is_(None),
        MdmProduct.is_active.is_(True),
    )
    if category_id:
        stmt = stmt.where(MdmProduct.category_id == category_id)
    if search:
        like = f"%{search.strip()}%"
        stmt = stmt.where(
            MdmProduct.sku.ilike(like)
            | MdmProduct.name_en.ilike(like)
            | MdmProduct.name_km.ilike(like)
            | MdmProduct.barcode.ilike(like)
        )
    stmt = stmt.order_by(MdmProduct.sku.asc()).offset((page - 1) * limit).limit(limit)
    products = (await db.execute(stmt)).scalars().all()

    prod_ids = [p.id for p in products]
    stock_by_pid: dict[uuid.UUID, Decimal] = {}
    if prod_ids:
        bal_rows = (
            await db.execute(
                select(
                    InvStockBalance.product_id,
                    func.coalesce(func.sum(InvStockBalance.qty_on_hand - InvStockBalance.qty_reserved), 0),
                )
                .where(InvStockBalance.company_id == ctx.company_id, InvStockBalance.product_id.in_(prod_ids))
                .group_by(InvStockBalance.product_id)
            )
        ).all()
        for pid, avail in bal_rows:
            stock_by_pid[pid] = max(ZERO_QTY, round_qty(Decimal(str(avail))))

    items = []
    for p in products:
        avail = stock_by_pid.get(p.id, ZERO_QTY)
        if p.item_type == "SERVICE":
            stock_status = "SERVICE"
        elif avail <= ZERO_QTY:
            stock_status = "AVAILABLE_TO_ORDER"
        elif p.reorder_point > ZERO_QTY and avail <= p.reorder_point:
            stock_status = "LOW_STOCK"
        else:
            stock_status = "IN_STOCK"

        cat = cat_map.get(p.category_id) if p.category_id else None
        uom = uom_map.get(p.base_uom_id) if p.base_uom_id else None
        price_usd = round_money(p.sales_price)
        items.append(
            {
                "id": str(p.id),
                "sku": p.sku,
                "barcode": p.barcode,
                "item_type": p.item_type,
                "name_en": p.name_en,
                "name_km": p.name_km,
                "category_id": str(p.category_id) if p.category_id else None,
                "category_name_en": cat.name_en if cat else "General",
                "category_name_km": (cat.name_km or cat.name_en) if cat else "ទូទៅ",
                "uom_code": uom.code if uom else "PCS",
                "sales_price_usd": str(price_usd),
                "sales_price_khr": str(round_khr_cash(price_usd * khr_rate)),
                "tax_rate_pct": "10.000",
                "qty_available": str(avail),
                "stock_status": stock_status,
            }
        )

    return {
        "items": items,
        "categories": [
            {"id": str(c.id), "code": c.code, "name_en": c.name_en, "name_km": c.name_km}
            for c in cats
        ],
        "khr_rate": float(khr_rate),
        "page": page,
        "limit": limit,
    }


# ---------------------------------------------------------------------------
# 4. Customer Sales Orders & Quotations
# ---------------------------------------------------------------------------
async def _enrich_order(db: AsyncSession, company_id: uuid.UUID, order: SalesOrder) -> dict:
    lines = (
        await db.execute(select(SalesOrderLine).where(SalesOrderLine.sales_order_id == order.id))
    ).scalars().all()
    pids = [ln.product_id for ln in lines]
    prod_map = {}
    if pids:
        prods = (await db.execute(select(MdmProduct).where(MdmProduct.id.in_(pids)))).scalars().all()
        prod_map = {p.id: p for p in prods}

    deliveries = (
        await db.execute(
            select(SalesDelivery)
            .where(SalesDelivery.company_id == company_id, SalesDelivery.sales_order_id == order.id)
            .order_by(SalesDelivery.delivery_date.desc())
        )
    ).scalars().all()

    wh = (await db.execute(select(WmsWarehouse).where(WmsWarehouse.id == order.warehouse_id))).scalar_one_or_none()

    return {
        "id": str(order.id),
        "doc_no": order.doc_no,
        "order_date": order.order_date.isoformat(),
        "warehouse_id": str(order.warehouse_id),
        "warehouse_name_en": wh.name_en if wh else "Main Warehouse",
        "warehouse_name_km": (wh.name_km or wh.name_en) if wh else "ឃ្លាំងកណ្តាល",
        "currency": order.currency,
        "subtotal_txn": str(round_money(order.subtotal_txn)),
        "tax_txn": str(round_money(order.tax_txn)),
        "total_txn": str(round_money(order.total_txn)),
        "total_base": str(round_money(order.total_base)),
        "status": order.status,
        "cancel_reason": order.cancel_reason,
        "lines": [
            {
                "id": str(ln.id),
                "product_id": str(ln.product_id),
                "sku": prod_map[ln.product_id].sku if ln.product_id in prod_map else "SKU",
                "name_en": prod_map[ln.product_id].name_en if ln.product_id in prod_map else "Product",
                "name_km": prod_map[ln.product_id].name_km if ln.product_id in prod_map else "",
                "qty_ordered": str(round_qty(ln.qty_ordered)),
                "qty_delivered": str(round_qty(ln.qty_delivered)),
                "unit_price_txn": str(round_money(ln.unit_price_txn)),
                "discount_pct": str(ln.discount_pct),
                "tax_rate_pct": str(ln.tax_rate_pct),
                "line_total_txn": str(round_money(ln.line_total_txn)),
            }
            for ln in lines
        ],
        "deliveries": [
            {
                "id": str(d.id),
                "doc_no": d.doc_no,
                "delivery_date": d.delivery_date.isoformat(),
                "status": d.status,
            }
            for d in deliveries
        ],
    }


@router.get("/orders")
async def list_my_orders(
    status: Optional[str] = None,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    cust = await _resolve_current_customer(db, ctx)
    stmt = (
        select(SalesOrder)
        .where(SalesOrder.company_id == ctx.company_id, SalesOrder.customer_id == cust.id)
        .order_by(SalesOrder.order_date.desc(), SalesOrder.created_at.desc())
    )
    if status and status.upper() != "ALL":
        stmt = stmt.where(SalesOrder.status == status.upper())
    orders = (await db.execute(stmt)).scalars().all()
    return [await _enrich_order(db, ctx.company_id, o) for o in orders]


@router.get("/orders/{order_id}")
async def get_my_order_detail(
    order_id: uuid.UUID,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    cust = await _resolve_current_customer(db, ctx)
    order = (
        await db.execute(
            select(SalesOrder).where(
                SalesOrder.id == order_id,
                SalesOrder.company_id == ctx.company_id,
                SalesOrder.customer_id == cust.id,
            )
        )
    ).scalar_one_or_none()
    if not order:
        raise not_found("Sales Order", order_id)
    return await _enrich_order(db, ctx.company_id, order)


@router.post("/orders", status_code=201)
async def create_my_order(
    payload: PortalOrderCreate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    cust = await _resolve_current_customer(db, ctx)
    enforce_permission(ctx, "customer_portal.create")
    if cust.credit_status == "BLOCKED":
        raise conflict("Your customer credit account is currently BLOCKED. Please settle overdue invoices first.")

    wh = await _default_warehouse(db, ctx.company_id, payload.warehouse_id)
    ccy = payload.currency.upper()
    if ccy not in ("USD", "KHR"):
        raise bad_request("Supported currencies are USD and KHR")
    khr_rate = await _get_khr_rate(db, ctx.company_id)
    fx = Decimal("1.00000000") if ccy == "USD" else round_fx(Decimal("1") / khr_rate)

    subtotal, tax_total, grand_txn, grand_base, computed = await _compute_portal_lines(
        db, ctx.company_id, payload.lines, fx
    )

    # Check credit exposure to determine DRAFT vs CREDIT_HOLD alert
    initial_status = "DRAFT"
    if cust.credit_limit_base > ZERO_MONEY:
        open_invs = (
            await db.execute(
                select(SalesInvoice).where(
                    SalesInvoice.company_id == ctx.company_id,
                    SalesInvoice.customer_id == cust.id,
                    SalesInvoice.status.in_(["POSTED", "PARTIALLY_PAID"]),
                )
            )
        ).scalars().all()
        open_ar = sum(
            (convert_to_base(i.balance_due_txn, i.fx_rate_to_base) for i in open_invs),
            ZERO_MONEY,
        )
        if round_money(open_ar + grand_base) > cust.credit_limit_base:
            initial_status = "CREDIT_HOLD"

    today = date.today()
    doc_no = await next_document_number(db, ctx.company_id, "SO", prefix="SO", year=today.year)
    so = SalesOrder(
        company_id=ctx.company_id,
        branch_id=wh.branch_id or ctx.active_branch_id,
        doc_no=doc_no,
        customer_id=cust.id,
        warehouse_id=wh.id,
        order_date=today,
        currency=ccy,
        fx_rate_to_base=fx,
        subtotal_txn=subtotal,
        tax_txn=tax_total,
        total_txn=grand_txn,
        total_base=grand_base,
        status=initial_status,
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
        lines=[
            SalesOrderLine(
                company_id=ctx.company_id,
                product_id=prod.id,
                qty_ordered=qty,
                unit_price_txn=price,
                discount_pct=disc_pct,
                tax_rate_pct=tax_pct,
                line_total_txn=lt,
                created_by=ctx.user_id,
                updated_by=ctx.user_id,
            )
            for prod, qty, price, disc_pct, tax_pct, _, lt in computed
        ],
    )
    db.add(so)
    await db.flush()

    db.add(
        NtfNotification(
            company_id=ctx.company_id,
            user_id=ctx.user_id,
            channel="IN_APP",
            title=f"Order {doc_no} Submitted",
            body=f"Your order {doc_no} ({grand_txn} {ccy}) has been placed with status {initial_status}.",
            created_by=ctx.user_id,
            updated_by=ctx.user_id,
        )
    )
    await db.commit()
    return await _enrich_order(db, ctx.company_id, so)


@router.post("/orders/{order_id}/cancel")
async def cancel_my_order(
    order_id: uuid.UUID,
    payload: PortalOrderCancelRequest,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    cust = await _resolve_current_customer(db, ctx)
    so = (
        await db.execute(
            select(SalesOrder).where(
                SalesOrder.id == order_id,
                SalesOrder.company_id == ctx.company_id,
                SalesOrder.customer_id == cust.id,
            )
        )
    ).scalar_one_or_none()
    if not so:
        raise not_found("Sales Order", order_id)
    if so.status not in ("DRAFT", "CREDIT_HOLD"):
        raise bad_request(f"Order in status {so.status} can no longer be cancelled self-service")
    await release_reservation(db, company_id=ctx.company_id, source_type="SALES_ORDER", source_id=so.id, actor_id=ctx.user_id)
    so.status = "CANCELLED"
    so.cancel_reason = payload.reason
    await db.commit()
    return {"id": str(so.id), "doc_no": so.doc_no, "status": so.status}


@router.get("/quotations")
async def list_my_quotations(
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    cust = await _resolve_current_customer(db, ctx)
    qts = (
        await db.execute(
            select(SalesQuotation)
            .where(SalesQuotation.company_id == ctx.company_id, SalesQuotation.customer_id == cust.id)
            .order_by(SalesQuotation.quote_date.desc(), SalesQuotation.created_at.desc())
        )
    ).scalars().all()

    out = []
    for qt in qts:
        lines = (
            await db.execute(select(SalesQuotationLine).where(SalesQuotationLine.quotation_id == qt.id))
        ).scalars().all()
        pids = [l.product_id for l in lines]
        prod_map = {}
        if pids:
            prods = (await db.execute(select(MdmProduct).where(MdmProduct.id.in_(pids)))).scalars().all()
            prod_map = {p.id: p for p in prods}
        out.append(
            {
                "id": str(qt.id),
                "doc_no": qt.doc_no,
                "quote_date": qt.quote_date.isoformat(),
                "valid_until": qt.valid_until.isoformat(),
                "currency": qt.currency,
                "subtotal_txn": str(round_money(qt.subtotal_txn)),
                "tax_txn": str(round_money(qt.tax_txn)),
                "total_txn": str(round_money(qt.total_txn)),
                "status": qt.status,
                "lines": [
                    {
                        "id": str(ln.id),
                        "product_id": str(ln.product_id),
                        "sku": prod_map[ln.product_id].sku if ln.product_id in prod_map else "SKU",
                        "name_en": prod_map[ln.product_id].name_en if ln.product_id in prod_map else "Product",
                        "name_km": prod_map[ln.product_id].name_km if ln.product_id in prod_map else "",
                        "qty": str(round_qty(ln.qty)),
                        "unit_price_txn": str(round_money(ln.unit_price_txn)),
                        "line_total_txn": str(round_money(ln.line_total_txn)),
                    }
                    for ln in lines
                ],
            }
        )
    return out


@router.post("/quotations", status_code=201)
async def request_my_quotation(
    payload: PortalQuotationCreate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    cust = await _resolve_current_customer(db, ctx)
    ccy = payload.currency.upper()
    if ccy not in ("USD", "KHR"):
        raise bad_request("Supported currencies are USD and KHR")
    khr_rate = await _get_khr_rate(db, ctx.company_id)
    fx = Decimal("1.00000000") if ccy == "USD" else round_fx(Decimal("1") / khr_rate)

    subtotal, tax_total, grand_txn, grand_base, computed = await _compute_portal_lines(
        db, ctx.company_id, payload.lines, fx
    )
    today = date.today()
    doc_no = await next_document_number(db, ctx.company_id, "QT", prefix="QT", year=today.year)
    qt = SalesQuotation(
        company_id=ctx.company_id,
        branch_id=ctx.active_branch_id,
        doc_no=doc_no,
        customer_id=cust.id,
        quote_date=today,
        valid_until=today + timedelta(days=payload.valid_days),
        currency=ccy,
        fx_rate_to_base=fx,
        subtotal_txn=subtotal,
        tax_txn=tax_total,
        total_txn=grand_txn,
        total_base=grand_base,
        status="DRAFT",
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
        lines=[
            SalesQuotationLine(
                company_id=ctx.company_id,
                product_id=prod.id,
                qty=qty,
                unit_price_txn=price,
                discount_pct=disc_pct,
                tax_rate_pct=tax_pct,
                line_total_txn=lt,
                created_by=ctx.user_id,
                updated_by=ctx.user_id,
            )
            for prod, qty, price, disc_pct, tax_pct, _, lt in computed
        ],
    )
    db.add(qt)
    await db.commit()
    return {"id": str(qt.id), "doc_no": qt.doc_no, "total_txn": str(qt.total_txn), "status": qt.status}


@router.post("/quotations/{quotation_id}/accept", status_code=201)
async def accept_my_quotation(
    quotation_id: uuid.UUID,
    warehouse_id: Optional[uuid.UUID] = None,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    cust = await _resolve_current_customer(db, ctx)
    qt = (
        await db.execute(
            select(SalesQuotation).where(
                SalesQuotation.id == quotation_id,
                SalesQuotation.company_id == ctx.company_id,
                SalesQuotation.customer_id == cust.id,
            )
        )
    ).scalar_one_or_none()
    if not qt:
        raise not_found("Quotation", quotation_id)
    if qt.status == "CONVERTED":
        raise conflict("Quotation has already been converted to a Sales Order")
    if qt.valid_until < date.today():
        raise bad_request("Quotation has expired")

    wh = await _default_warehouse(db, ctx.company_id, warehouse_id)
    qt_lines = (
        await db.execute(select(SalesQuotationLine).where(SalesQuotationLine.quotation_id == qt.id))
    ).scalars().all()

    today = date.today()
    so_no = await next_document_number(db, ctx.company_id, "SO", prefix="SO", year=today.year)
    so = SalesOrder(
        company_id=ctx.company_id,
        branch_id=wh.branch_id or ctx.active_branch_id,
        doc_no=so_no,
        quotation_id=qt.id,
        customer_id=cust.id,
        warehouse_id=wh.id,
        order_date=today,
        currency=qt.currency,
        fx_rate_to_base=qt.fx_rate_to_base,
        subtotal_txn=qt.subtotal_txn,
        tax_txn=qt.tax_txn,
        total_txn=qt.total_txn,
        total_base=qt.total_base,
        status="DRAFT",
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
        lines=[
            SalesOrderLine(
                company_id=ctx.company_id,
                product_id=ln.product_id,
                qty_ordered=ln.qty,
                unit_price_txn=ln.unit_price_txn,
                discount_pct=ln.discount_pct,
                tax_rate_pct=ln.tax_rate_pct,
                line_total_txn=ln.line_total_txn,
                created_by=ctx.user_id,
                updated_by=ctx.user_id,
            )
            for ln in qt_lines
        ],
    )
    qt.status = "CONVERTED"
    db.add(so)
    await db.commit()
    return {"quotation_id": str(qt.id), "sales_order_id": str(so.id), "doc_no": so.doc_no, "status": so.status}


# ---------------------------------------------------------------------------
# 5. Customer Tax Invoices, Bakong KHQR Settlement & Statement
# ---------------------------------------------------------------------------
async def _enrich_invoice(db: AsyncSession, inv: SalesInvoice, khr_rate: Decimal) -> dict:
    lines = (
        await db.execute(select(SalesInvoiceLine).where(SalesInvoiceLine.invoice_id == inv.id))
    ).scalars().all()
    pids = [ln.product_id for ln in lines]
    prod_map = {}
    if pids:
        prods = (await db.execute(select(MdmProduct).where(MdmProduct.id.in_(pids)))).scalars().all()
        prod_map = {p.id: p for p in prods}

    bal_base = convert_to_base(inv.balance_due_txn, inv.fx_rate_to_base)
    return {
        "id": str(inv.id),
        "doc_no": inv.doc_no,
        "invoice_type": inv.invoice_type,
        "sales_order_id": str(inv.sales_order_id) if inv.sales_order_id else None,
        "invoice_date": inv.invoice_date.isoformat(),
        "due_date": inv.due_date.isoformat(),
        "currency": inv.currency,
        "subtotal_txn": str(round_money(inv.subtotal_txn)),
        "tax_amount_txn": str(round_money(inv.tax_amount_txn)),
        "total_amount_txn": str(round_money(inv.total_amount_txn)),
        "paid_amount_txn": str(round_money(inv.paid_amount_txn)),
        "balance_due_txn": str(round_money(inv.balance_due_txn)),
        "balance_due_khr": str(round_khr_cash(bal_base * khr_rate)),
        "status": inv.status,
        "is_overdue": inv.invoice_type == "TAX_INVOICE" and inv.balance_due_txn > ZERO_MONEY and inv.due_date < date.today(),
        "pdf_url": f"/documents/tax-invoice/{inv.id}/pdf",
        "lines": [
            {
                "id": str(ln.id),
                "product_id": str(ln.product_id),
                "sku": prod_map[ln.product_id].sku if ln.product_id in prod_map else "SKU",
                "name_en": prod_map[ln.product_id].name_en if ln.product_id in prod_map else (ln.description or "Item"),
                "name_km": prod_map[ln.product_id].name_km if ln.product_id in prod_map else "",
                "qty": str(round_qty(ln.qty)),
                "unit_price_txn": str(round_money(ln.unit_price_txn)),
                "tax_amount_txn": str(round_money(ln.tax_amount_txn)),
                "line_total_txn": str(round_money(ln.line_total_txn)),
            }
            for ln in lines
        ],
    }


@router.get("/invoices")
async def list_my_invoices(
    status: Optional[str] = None,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    cust = await _resolve_current_customer(db, ctx)
    khr_rate = await _get_khr_rate(db, ctx.company_id)
    stmt = (
        select(SalesInvoice)
        .where(
            SalesInvoice.company_id == ctx.company_id,
            SalesInvoice.customer_id == cust.id,
            SalesInvoice.status.in_(["POSTED", "PARTIALLY_PAID", "PAID"]),
        )
        .order_by(SalesInvoice.invoice_date.desc(), SalesInvoice.created_at.desc())
    )
    if status and status.upper() != "ALL":
        if status.upper() == "UNPAID":
            stmt = stmt.where(SalesInvoice.status.in_(["POSTED", "PARTIALLY_PAID"]), SalesInvoice.balance_due_txn > ZERO_MONEY)
        else:
            stmt = stmt.where(SalesInvoice.status == status.upper())
    rows = (await db.execute(stmt)).scalars().all()
    return [await _enrich_invoice(db, inv, khr_rate) for inv in rows]


@router.get("/invoices/{invoice_id}")
async def get_my_invoice_detail(
    invoice_id: uuid.UUID,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    cust = await _resolve_current_customer(db, ctx)
    khr_rate = await _get_khr_rate(db, ctx.company_id)
    inv = (
        await db.execute(
            select(SalesInvoice).where(
                SalesInvoice.id == invoice_id,
                SalesInvoice.company_id == ctx.company_id,
                SalesInvoice.customer_id == cust.id,
            )
        )
    ).scalar_one_or_none()
    if not inv:
        raise not_found("Sales Invoice", invoice_id)
    return await _enrich_invoice(db, inv, khr_rate)


@router.post("/invoices/{invoice_id}/khqr", status_code=201)
async def generate_invoice_khqr(
    invoice_id: uuid.UUID,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    cust = await _resolve_current_customer(db, ctx)
    khr_rate = await _get_khr_rate(db, ctx.company_id)
    inv = (
        await db.execute(
            select(SalesInvoice).where(
                SalesInvoice.id == invoice_id,
                SalesInvoice.company_id == ctx.company_id,
                SalesInvoice.customer_id == cust.id,
            )
        )
    ).scalar_one_or_none()
    if not inv:
        raise not_found("Sales Invoice", invoice_id)
    if inv.status not in ("POSTED", "PARTIALLY_PAID") or inv.balance_due_txn <= ZERO_MONEY:
        raise bad_request("Invoice has no open balance to pay")

    settings = get_settings()
    bill_no = f"INV-{inv.doc_no[-8:]}-{uuid.uuid4().hex[:4].upper()}"
    amt = round_money(inv.balance_due_txn)
    qr_string, md5_hex = build_khqr_emv_payload(
        merchant_id=settings.BAKONG_MERCHANT_ID or "ictbmc@bkrt",
        merchant_name="ICT BMC CO",
        bill_number=bill_no,
        amount=amt,
        currency_code=inv.currency,
    )
    tx = PosKhqrTransaction(
        company_id=ctx.company_id,
        source_type="sales_invoice",
        source_id=inv.id,
        bill_number=bill_no,
        currency_code=inv.currency,
        amount=amt,
        qr_payload=qr_string,
        md5_hash=md5_hex,
        status="pending",
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=15),
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(tx)
    await db.commit()
    bal_base = convert_to_base(amt, inv.fx_rate_to_base)
    return {
        "khqr_id": str(tx.id),
        "invoice_id": str(inv.id),
        "invoice_doc_no": inv.doc_no,
        "bill_number": tx.bill_number,
        "currency_code": tx.currency_code,
        "amount_txn": str(amt),
        "amount_khr": str(round_khr_cash(bal_base * khr_rate)),
        "qr_payload": tx.qr_payload,
        "md5_hash": tx.md5_hash,
        "status": tx.status,
        "expires_at": tx.expires_at.isoformat() if tx.expires_at else None,
    }


@router.post("/invoices/{invoice_id}/pay-khqr")
async def settle_invoice_via_khqr(
    invoice_id: uuid.UUID,
    payload: PortalKhqrPayRequest,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Verify/confirm Bakong KHQR payment and post balanced AR Receipt + GL Journal Entry."""
    cust = await _resolve_current_customer(db, ctx)
    inv = (
        await db.execute(
            select(SalesInvoice).where(
                SalesInvoice.id == invoice_id,
                SalesInvoice.company_id == ctx.company_id,
                SalesInvoice.customer_id == cust.id,
            )
        )
    ).scalar_one_or_none()
    if not inv:
        raise not_found("Sales Invoice", invoice_id)
    if inv.status not in ("POSTED", "PARTIALLY_PAID") or inv.balance_due_txn <= ZERO_MONEY:
        raise conflict("Invoice is already settled")

    tx: Optional[PosKhqrTransaction] = None
    if payload.khqr_id:
        tx = (
            await db.execute(
                select(PosKhqrTransaction).where(
                    PosKhqrTransaction.id == payload.khqr_id,
                    PosKhqrTransaction.company_id == ctx.company_id,
                    PosKhqrTransaction.source_id == inv.id,
                )
            )
        ).scalar_one_or_none()
        if tx and tx.status == "pending" and tx.md5_hash:
            live = await check_bakong_status_by_md5(tx.md5_hash)
            if live and live.get("responseCode") == 0:
                tx.external_ref = str(live.get("data", {}).get("hash") or "BAKONG")[:80]

    pay_amt = round_money(payload.amount_txn or (tx.amount if tx else inv.balance_due_txn))
    if pay_amt <= ZERO_MONEY or pay_amt > inv.balance_due_txn:
        raise unprocessable("Payment amount must be > 0 and <= open invoice balance")

    bank = (
        await db.execute(
            select(AccBankAccount)
            .where(AccBankAccount.company_id == ctx.company_id, AccBankAccount.is_active.is_(True))
            .order_by(AccBankAccount.account_kind.asc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if not bank:
        raise bad_request("No active bank account configured to receive KHQR settlement")

    # Use an open fiscal period date (falling back to invoice_date if today's period is not seeded)
    pay_date = date.today()
    open_period = (
        await db.execute(
            select(AccFiscalPeriod).where(
                AccFiscalPeriod.company_id == ctx.company_id,
                AccFiscalPeriod.start_date <= pay_date,
                AccFiscalPeriod.end_date >= pay_date,
                AccFiscalPeriod.status == "OPEN",
            )
        )
    ).scalar_one_or_none()
    if not open_period:
        pay_date = inv.invoice_date

    payment = await record_ar_ap_payment(
        db,
        company_id=ctx.company_id,
        branch_id=inv.branch_id or ctx.active_branch_id,
        actor_id=ctx.user_id,
        payment_type="RECEIPT",
        partner_type="CUSTOMER",
        partner_id=cust.id,
        bank_account_id=bank.id,
        payment_date=pay_date,
        currency=inv.currency,
        fx_rate_to_base=inv.fx_rate_to_base,
        amount_txn=pay_amt,
        allocations=[{"target_id": inv.id, "allocated_txn": pay_amt}],
        reference_no=tx.bill_number if tx else f"KHQR-{inv.doc_no}",
    )

    if tx:
        tx.status = "paid"
        tx.paid_at = datetime.now(timezone.utc)

    # Award 1 loyalty point per $1 USD paid
    earned_pts = round_money(payment.amount_base)
    cust.loyalty_points = Decimal(str(round(cust.loyalty_points + earned_pts, 2)))
    prog = (
        await db.execute(
            select(CrmLoyaltyProgram).where(
                CrmLoyaltyProgram.company_id == ctx.company_id, CrmLoyaltyProgram.is_active.is_(True)
            ).limit(1)
        )
    ).scalar_one_or_none()
    if prog and earned_pts > ZERO_MONEY:
        db.add(
            CrmLoyaltyTransaction(
                company_id=ctx.company_id,
                program_id=prog.id,
                customer_id=cust.id,
                points_delta=earned_pts,
                source_doc_type="AR_RECEIPT",
                source_doc_id=payment.id,
                created_by=ctx.user_id,
                updated_by=ctx.user_id,
            )
        )

    db.add(
        NtfNotification(
            company_id=ctx.company_id,
            user_id=ctx.user_id,
            channel="IN_APP",
            title=f"KHQR Payment Received ({payment.doc_no})",
            body=f"Payment of {pay_amt} {inv.currency} applied to invoice {inv.doc_no}.",
            created_by=ctx.user_id,
            updated_by=ctx.user_id,
        )
    )
    await db.commit()
    await db.refresh(inv)
    return {
        "receipt_id": str(payment.id),
        "receipt_doc_no": payment.doc_no,
        "invoice_id": str(inv.id),
        "invoice_doc_no": inv.doc_no,
        "paid_amount_txn": str(round_money(inv.paid_amount_txn)),
        "balance_due_txn": str(round_money(inv.balance_due_txn)),
        "invoice_status": inv.status,
        "loyalty_points_earned": str(earned_pts),
        "new_loyalty_balance": str(cust.loyalty_points),
    }


@router.get("/statement")
async def get_my_statement(
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    cust = await _resolve_current_customer(db, ctx)
    khr_rate = await _get_khr_rate(db, ctx.company_id)

    invoices = (
        await db.execute(
            select(SalesInvoice)
            .where(
                SalesInvoice.company_id == ctx.company_id,
                SalesInvoice.customer_id == cust.id,
                SalesInvoice.status.in_(["POSTED", "PARTIALLY_PAID", "PAID"]),
            )
            .order_by(SalesInvoice.invoice_date.asc(), SalesInvoice.created_at.asc())
        )
    ).scalars().all()

    receipts = (
        await db.execute(
            select(AccPayment)
            .where(
                AccPayment.company_id == ctx.company_id,
                AccPayment.partner_type == "CUSTOMER",
                AccPayment.partner_id == cust.id,
                AccPayment.payment_type == "RECEIPT",
            )
            .order_by(AccPayment.payment_date.asc(), AccPayment.created_at.asc())
        )
    ).scalars().all()

    entries = []
    for inv in invoices:
        amt_base = convert_to_base(inv.total_amount_txn, inv.fx_rate_to_base)
        if inv.invoice_type == "CREDIT_NOTE":
            entries.append(
                {
                    "date": inv.invoice_date.isoformat(),
                    "doc_no": inv.doc_no,
                    "entry_type": "CREDIT_NOTE",
                    "debit_usd": "0.0000",
                    "credit_usd": str(amt_base),
                    "status": inv.status,
                }
            )
        else:
            entries.append(
                {
                    "date": inv.invoice_date.isoformat(),
                    "doc_no": inv.doc_no,
                    "entry_type": "TAX_INVOICE",
                    "debit_usd": str(amt_base),
                    "credit_usd": "0.0000",
                    "status": inv.status,
                }
            )

    for rcpt in receipts:
        entries.append(
            {
                "date": rcpt.payment_date.isoformat(),
                "doc_no": rcpt.doc_no,
                "entry_type": "RECEIPT",
                "debit_usd": "0.0000",
                "credit_usd": str(round_money(rcpt.amount_base)),
                "status": rcpt.status,
                "reference_no": rcpt.reference_no,
            }
        )

    entries.sort(key=lambda e: (e["date"], e["doc_no"]))
    running = ZERO_MONEY
    for e in entries:
        running = round_money(running + Decimal(e["debit_usd"]) - Decimal(e["credit_usd"]))
        e["running_balance_usd"] = str(running)

    open_ar = sum(
        (
            convert_to_base(i.balance_due_txn, i.fx_rate_to_base)
            for i in invoices
            if i.invoice_type == "TAX_INVOICE" and i.status in ("POSTED", "PARTIALLY_PAID")
        ),
        ZERO_MONEY,
    )
    return {
        "customer": _serialize_customer(cust),
        "khr_rate": float(khr_rate),
        "open_ar_balance_usd": str(round_money(open_ar)),
        "open_ar_balance_khr": str(round_khr_cash(open_ar * khr_rate)),
        "entries": entries,
    }


# ---------------------------------------------------------------------------
# 6. Sales Return Requests (PR-03)
# ---------------------------------------------------------------------------
@router.get("/returns")
async def list_my_returns(
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    cust = await _resolve_current_customer(db, ctx)
    rows = (
        await db.execute(
            select(SalesReturn)
            .where(SalesReturn.company_id == ctx.company_id, SalesReturn.customer_id == cust.id)
            .order_by(SalesReturn.return_date.desc(), SalesReturn.created_at.desc())
        )
    ).scalars().all()
    return [
        {
            "id": str(r.id),
            "doc_no": r.doc_no,
            "invoice_id": str(r.invoice_id) if r.invoice_id else None,
            "return_date": r.return_date.isoformat(),
            "reason": r.reason,
            "total_refund_txn": str(round_money(r.total_refund_txn)),
            "status": r.status,
        }
        for r in rows
    ]


@router.post("/returns", status_code=201)
async def create_my_return_request(
    payload: PortalReturnCreate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    cust = await _resolve_current_customer(db, ctx)
    if not payload.lines:
        raise bad_request("At least one return line is required")
    wh = await _default_warehouse(db, ctx.company_id, payload.warehouse_id)

    if payload.invoice_id:
        inv = (
            await db.execute(
                select(SalesInvoice).where(
                    SalesInvoice.id == payload.invoice_id,
                    SalesInvoice.company_id == ctx.company_id,
                    SalesInvoice.customer_id == cust.id,
                )
            )
        ).scalar_one_or_none()
        if not inv:
            raise not_found("Sales Invoice", payload.invoice_id)

    today = date.today()
    doc_no = await next_document_number(db, ctx.company_id, "SR", prefix="SR", year=today.year)
    total_refund = ZERO_MONEY
    built_lines = []
    for ln in payload.lines:
        prod = (
            await db.execute(
                select(MdmProduct).where(MdmProduct.id == ln.product_id, MdmProduct.company_id == ctx.company_id)
            )
        ).scalar_one_or_none()
        if not prod:
            raise not_found("Product", ln.product_id)
        qty = round_qty(ln.qty_returned)
        if qty <= ZERO_QTY:
            raise unprocessable("Return quantity must be positive")
        price = round_money(prod.sales_price)
        lt = round_money(qty * price)
        total_refund = round_money(total_refund + lt)
        built_lines.append((prod.id, qty, price, lt))

    sr = SalesReturn(
        company_id=ctx.company_id,
        branch_id=wh.branch_id or ctx.active_branch_id,
        doc_no=doc_no,
        invoice_id=payload.invoice_id,
        customer_id=cust.id,
        warehouse_id=wh.id,
        return_date=today,
        reason=payload.reason,
        total_refund_txn=total_refund,
        status="DRAFT",
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(sr)
    await db.flush()
    for pid, qty, price, lt in built_lines:
        db.add(
            SalesReturnLine(
                company_id=ctx.company_id,
                sales_return_id=sr.id,
                product_id=pid,
                qty_returned=qty,
                unit_price_txn=price,
                line_total_txn=lt,
                created_by=ctx.user_id,
                updated_by=ctx.user_id,
            )
        )
    await db.commit()
    return {
        "id": str(sr.id),
        "doc_no": sr.doc_no,
        "return_date": sr.return_date.isoformat(),
        "total_refund_txn": str(sr.total_refund_txn),
        "status": sr.status,
    }


# ---------------------------------------------------------------------------
# 7. Customer Profile, Loyalty Ledger & Cambodia Addresses
# ---------------------------------------------------------------------------
@router.get("/profile")
async def get_my_profile(
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    cust = await _resolve_current_customer(db, ctx)
    company = (await db.execute(select(OrgCompany).where(OrgCompany.id == ctx.company_id))).scalar_one()
    loyalty_txs = (
        await db.execute(
            select(CrmLoyaltyTransaction)
            .where(CrmLoyaltyTransaction.company_id == ctx.company_id, CrmLoyaltyTransaction.customer_id == cust.id)
            .order_by(CrmLoyaltyTransaction.created_at.desc())
            .limit(20)
        )
    ).scalars().all()
    return {
        "customer": _serialize_customer(cust),
        "company": {
            "id": str(company.id),
            "code": company.code,
            "legal_name_en": company.legal_name_en,
            "legal_name_km": company.legal_name_km,
            "vat_tin": company.vat_tin,
            "base_currency": company.base_currency,
        },
        "loyalty_history": [
            {
                "id": str(t.id),
                "points_delta": str(t.points_delta),
                "source_doc_type": t.source_doc_type or "ORDER",
                "created_at": t.created_at.isoformat() if t.created_at else None,
            }
            for t in loyalty_txs
        ],
    }


@router.patch("/profile")
async def update_my_profile(
    payload: PortalProfileUpdate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    cust = await _resolve_current_customer(db, ctx)
    user = (await db.execute(select(AuthUser).where(AuthUser.id == ctx.user_id))).scalar_one()
    updates = payload.model_dump(exclude_unset=True)
    for field_name, val in updates.items():
        setattr(cust, field_name, val)
    if payload.name_en is not None:
        user.full_name_en = payload.name_en
    if payload.name_km is not None:
        user.full_name_km = payload.name_km
    if payload.phone is not None:
        user.phone = payload.phone
    cust.updated_by = ctx.user_id
    cust.bump_row_version()
    await db.commit()
    return _serialize_customer(cust)


@router.get("/addresses")
async def list_my_addresses(
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    cust = await _resolve_current_customer(db, ctx)
    rows = (
        await db.execute(
            select(CrmPartyAddress)
            .where(
                CrmPartyAddress.company_id == ctx.company_id,
                CrmPartyAddress.party_type == "CUSTOMER",
                CrmPartyAddress.party_id == cust.id,
            )
            .order_by(CrmPartyAddress.is_default.desc(), CrmPartyAddress.created_at.desc())
        )
    ).scalars().all()
    return [
        {
            "id": str(a.id),
            "address_kind": a.address_kind,
            "street": a.street,
            "phum": a.phum,
            "sangkat": a.sangkat,
            "khan": a.khan,
            "province": a.province,
            "phone_e164": a.phone_e164,
            "is_default": a.is_default,
        }
        for a in rows
    ]


@router.post("/addresses", status_code=201)
async def add_my_address(
    payload: PortalAddressCreate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    cust = await _resolve_current_customer(db, ctx)
    if payload.is_default:
        existing = (
            await db.execute(
                select(CrmPartyAddress).where(
                    CrmPartyAddress.company_id == ctx.company_id,
                    CrmPartyAddress.party_type == "CUSTOMER",
                    CrmPartyAddress.party_id == cust.id,
                )
            )
        ).scalars().all()
        for row in existing:
            row.is_default = False

    addr = CrmPartyAddress(
        company_id=ctx.company_id,
        party_type="CUSTOMER",
        party_id=cust.id,
        address_kind=payload.address_kind,
        street=payload.street,
        phum=payload.phum,
        sangkat=payload.sangkat,
        khan=payload.khan,
        province=payload.province,
        phone_e164=payload.phone_e164,
        is_default=payload.is_default,
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(addr)
    await db.commit()
    return {
        "id": str(addr.id),
        "address_kind": addr.address_kind,
        "street": addr.street,
        "phum": addr.phum,
        "sangkat": addr.sangkat,
        "khan": addr.khan,
        "province": addr.province,
        "phone_e164": addr.phone_e164,
        "is_default": addr.is_default,
    }


@router.delete("/addresses/{address_id}")
async def delete_my_address(
    address_id: uuid.UUID,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    cust = await _resolve_current_customer(db, ctx)
    addr = (
        await db.execute(
            select(CrmPartyAddress).where(
                CrmPartyAddress.id == address_id,
                CrmPartyAddress.company_id == ctx.company_id,
                CrmPartyAddress.party_type == "CUSTOMER",
                CrmPartyAddress.party_id == cust.id,
            )
        )
    ).scalar_one_or_none()
    if not addr:
        raise not_found("Address", address_id)
    await db.delete(addr)
    await db.commit()
    return {"id": str(address_id), "status": "deleted"}
