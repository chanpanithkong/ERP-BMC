"""Generic DRY SQLAlchemy CRUD, workflow state transitions, and sub-resource handler factory for SRS endpoints."""

import csv
import io
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Optional

from fastapi import Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import Boolean, Date, DateTime, Integer, Numeric, SmallInteger, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import bad_request, conflict, not_found
from app.core.rbac import CurrentUserContext, enforce_permission, enforce_row_version, enforce_sod
from app.modules.admin.service import write_audit_log


def _serialize_value(val: Any) -> Any:
    if isinstance(val, uuid.UUID):
        return str(val)
    if isinstance(val, (datetime, date)):
        return val.isoformat()
    if isinstance(val, Decimal):
        return str(val)
    return val


def serialize_model(obj: Any, fields: Optional[list[str]] = None) -> dict[str, Any]:
    data: dict[str, Any] = {}
    cols = [c.name for c in obj.__table__.columns]
    for col in cols:
        if col in ("password_hash", "mfa_secret_enc", "secret_encrypted", "mfa_backup_codes_hash"):
            continue
        if fields and col not in fields:
            continue
        data[col] = _serialize_value(getattr(obj, col, None))
    if not fields or "row_version" in fields:
        data["row_version"] = getattr(obj, "row_version", getattr(obj, "version", 1))
    return data


def _coerce_column_value(col: Any, val: Any) -> Any:
    if val is None:
        return None
    col_type = col.type
    try:
        type_name = col_type.__class__.__name__.upper()
        if "GUID" in type_name or "UUID" in type_name:
            return val if isinstance(val, uuid.UUID) else uuid.UUID(str(val))
        if isinstance(col_type, Boolean):
            if isinstance(val, bool):
                return val
            return str(val).strip().lower() in ("1", "true", "yes", "on")
        if isinstance(col_type, (Integer, SmallInteger)):
            return int(val)
        if isinstance(col_type, Numeric):
            return Decimal(str(val))
        if isinstance(col_type, Date) and not isinstance(col_type, DateTime):
            return val if isinstance(val, date) else date.fromisoformat(str(val)[:10])
        if isinstance(col_type, DateTime):
            return val if isinstance(val, datetime) else datetime.fromisoformat(str(val).replace("Z", "+00:00"))
    except Exception as exc:
        raise bad_request(f"Invalid value for field '{col.name}': {exc}") from exc
    return val


async def crud_list(
    db: AsyncSession,
    model: Any,
    ctx: CurrentUserContext,
    perm: Optional[str] = None,
    page: int = 1,
    limit: int = 50,
    search: Optional[str] = None,
    fields: Optional[str] = None,
    filters: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    if perm:
        enforce_permission(ctx, perm)
    stmt = select(model)
    if hasattr(model, "company_id"):
        stmt = stmt.where(model.company_id == ctx.company_id)
    if hasattr(model, "deleted_at"):
        stmt = stmt.where(model.deleted_at.is_(None))
    if filters:
        for k, v in filters.items():
            if hasattr(model, k) and v is not None:
                stmt = stmt.where(getattr(model, k) == v)
    if hasattr(model, "created_at"):
        stmt = stmt.order_by(model.created_at.desc())
    rows = (await db.execute(stmt.offset((max(1, page) - 1) * limit).limit(min(limit, 500)))).scalars().all()
    if search:
        s_low = search.lower()
        filtered = []
        for r in rows:
            blob = " ".join(str(getattr(r, c.name, "") or "") for c in r.__table__.columns).lower()
            if s_low in blob:
                filtered.append(r)
        rows = filtered
    field_list = [f.strip() for f in fields.split(",") if f.strip()] if fields else None
    return {
        "items": [serialize_model(r, field_list) for r in rows],
        "page": page,
        "limit": limit,
        "total": len(rows),
    }


def _get_child_line_spec(model_name: str):
    """Map parent document ORM classes to their (LineModel, fk_column_name) pair."""
    from app.modules.accounting.models import AccJournalLine
    from app.modules.manufacturing.models import MfgBomLine
    from app.modules.purchasing.models import (
        PurBillLine,
        PurGrnLine,
        PurOrderLine,
        PurReturnLine,
        PurRfqLine,
    )
    from app.modules.sales.models import (
        SalesDeliveryLine,
        SalesInvoiceLine,
        SalesOrderLine,
        SalesQuotationLine,
        SalesReturnLine,
    )

    specs = {
        "SalesQuotation": (SalesQuotationLine, "quotation_id"),
        "SalesOrder": (SalesOrderLine, "sales_order_id"),
        "SalesDelivery": (SalesDeliveryLine, "delivery_id"),
        "SalesInvoice": (SalesInvoiceLine, "invoice_id"),
        "SalesReturn": (SalesReturnLine, "sales_return_id"),
        "PurOrder": (PurOrderLine, "purchase_order_id"),
        "PurGoodsReceipt": (PurGrnLine, "grn_id"),
        "PurSupplierBill": (PurBillLine, "bill_id"),
        "PurReturn": (PurReturnLine, "purchase_return_id"),
        "PurRfq": (PurRfqLine, "rfq_id"),
        "AccJournalEntry": (AccJournalLine, "journal_entry_id"),
        "MfgBom": (MfgBomLine, "bom_id"),
    }
    return specs.get(model_name)


async def crud_get(
    db: AsyncSession,
    model: Any,
    ctx: CurrentUserContext,
    record_id: uuid.UUID,
    perm: Optional[str] = None,
    fields: Optional[str] = None,
) -> dict[str, Any]:
    if perm:
        enforce_permission(ctx, perm)
    stmt = select(model).where(model.id == record_id)
    if hasattr(model, "company_id"):
        stmt = stmt.where(model.company_id == ctx.company_id)
    if hasattr(model, "deleted_at"):
        stmt = stmt.where(model.deleted_at.is_(None))
    obj = (await db.execute(stmt)).scalar_one_or_none()
    if not obj:
        raise not_found(model.__name__, record_id)
    field_list = [f.strip() for f in fields.split(",") if f.strip()] if fields else None
    result = serialize_model(obj, field_list)
    if not field_list or "lines" in field_list:
        line_spec = _get_child_line_spec(model.__name__)
        if line_spec:
            line_model, fk_col = line_spec
            line_rows = (
                await db.execute(select(line_model).where(getattr(line_model, fk_col) == obj.id))
            ).scalars().all()
            result["lines"] = [serialize_model(ln) for ln in line_rows]
    return result


async def crud_create(
    db: AsyncSession,
    model: Any,
    ctx: CurrentUserContext,
    payload: dict[str, Any],
    perm: Optional[str] = None,
) -> dict[str, Any]:
    if perm:
        enforce_permission(ctx, perm)
    col_map = {c.name: c for c in model.__table__.columns}
    kwargs: dict[str, Any] = {}
    if "company_id" in col_map and "company_id" not in payload:
        kwargs["company_id"] = ctx.company_id
    if "tenant_id" in col_map and "tenant_id" not in payload and ctx.tenant_id:
        kwargs["tenant_id"] = ctx.tenant_id
    if "created_by" in col_map:
        kwargs["created_by"] = ctx.user_id
    if "updated_by" in col_map:
        kwargs["updated_by"] = ctx.user_id
    if "doc_no" in col_map and not payload.get("doc_no"):
        kwargs["doc_no"] = f"{model.__tablename__[:3].upper()}-{uuid.uuid4().hex[:8].upper()}"
    if "doc_date" in col_map and not payload.get("doc_date"):
        kwargs["doc_date"] = date.today()

    for key, val in payload.items():
        if key in col_map and key not in ("id", "created_at", "updated_at", "version"):
            kwargs[key] = _coerce_column_value(col_map[key], val)

    try:
        obj = model(**kwargs)
        db.add(obj)
        await db.flush()
    except Exception as exc:
        await db.rollback()
        raise conflict(f"Could not create {model.__tablename__}: {exc}") from exc

    if hasattr(model, "company_id"):
        await write_audit_log(
            db,
            company_id=ctx.company_id,
            actor_id=ctx.user_id,
            entity_type=model.__tablename__,
            entity_id=obj.id,
            action="CREATED",
        )
    await db.commit()
    await db.refresh(obj)
    return serialize_model(obj)


async def crud_patch(
    db: AsyncSession,
    model: Any,
    ctx: CurrentUserContext,
    record_id: uuid.UUID,
    payload: dict[str, Any],
    perm: Optional[str] = None,
) -> dict[str, Any]:
    if perm:
        enforce_permission(ctx, perm)
    stmt = select(model).where(model.id == record_id)
    if hasattr(model, "company_id"):
        stmt = stmt.where(model.company_id == ctx.company_id)
    if hasattr(model, "deleted_at"):
        stmt = stmt.where(model.deleted_at.is_(None))
    obj = (await db.execute(stmt)).scalar_one_or_none()
    if not obj:
        raise not_found(model.__name__, record_id)

    row_version = payload.pop("row_version", None)
    enforce_row_version(obj, row_version, model.__name__)

    col_map = {c.name: c for c in model.__table__.columns}
    for key, val in payload.items():
        if key in col_map and key not in ("id", "company_id", "tenant_id", "created_at", "created_by", "version"):
            setattr(obj, key, _coerce_column_value(col_map[key], val))
    if hasattr(obj, "updated_by"):
        obj.updated_by = ctx.user_id
    if hasattr(obj, "bump_row_version"):
        obj.bump_row_version()

    if hasattr(model, "company_id"):
        await write_audit_log(
            db,
            company_id=ctx.company_id,
            actor_id=ctx.user_id,
            entity_type=model.__tablename__,
            entity_id=obj.id,
            action="UPDATED",
        )
    await db.commit()
    await db.refresh(obj)
    return serialize_model(obj)


async def crud_delete(
    db: AsyncSession,
    model: Any,
    ctx: CurrentUserContext,
    record_id: uuid.UUID,
    perm: Optional[str] = None,
) -> dict[str, Any]:
    if perm:
        enforce_permission(ctx, perm)
    stmt = select(model).where(model.id == record_id)
    if hasattr(model, "company_id"):
        stmt = stmt.where(model.company_id == ctx.company_id)
    if hasattr(model, "deleted_at"):
        stmt = stmt.where(model.deleted_at.is_(None))
    obj = (await db.execute(stmt)).scalar_one_or_none()
    if not obj:
        raise not_found(model.__name__, record_id)
    status_val = getattr(obj, "status", None)
    if status_val and str(status_val).upper() in ("POSTED", "PAID", "CLOSED", "COMPLETED"):
        raise bad_request("Cannot delete posted, paid, or closed documents; reverse or cancel instead")
    if hasattr(obj, "deleted_at"):
        obj.deleted_at = datetime.now(timezone.utc)
    else:
        await db.delete(obj)
    if hasattr(model, "company_id"):
        await write_audit_log(
            db,
            company_id=ctx.company_id,
            actor_id=ctx.user_id,
            entity_type=model.__tablename__,
            entity_id=obj.id,
            action="DELETED",
        )
    await db.commit()
    return {"id": str(record_id), "deleted": True}


ACTION_STATUS_MAP: dict[str, tuple[Optional[str], bool]] = {
    "submit": ("SUBMITTED", False),
    "approve": ("APPROVED", True),
    "reject": ("REJECTED", True),
    "post": ("POSTED", True),
    "reverse": ("REVERSED", False),
    "cancel": ("CANCELLED", False),
    "activate": ("ACTIVE", False),
    "deactivate": ("INACTIVE", False),
    "complete": ("COMPLETED", False),
    "start": ("IN_PROGRESS", False),
    "hold": ("ON_HOLD", False),
    "close": ("CLOSED", False),
    "reopen": ("OPEN", False),
    "qualify": ("QUALIFIED", False),
    "win": ("WON", False),
    "lose": ("LOST", False),
    "confirm": ("CONFIRMED", False),
    "release": ("RELEASED", False),
    "lock": ("LOCKED", False),
    "unlock": ("ACTIVE", False),
    "revoke": ("REVOKED", False),
    "renew": ("ACTIVE", False),
    "freeze": ("FROZEN", False),
    "apply": ("APPLIED", False),
    "settle": ("SETTLED", False),
    "dispatch": ("DISPATCHED", False),
    "pack": ("PACKED", False),
    "pick": ("PICKED", False),
    "receive": ("RECEIVED", False),
    "ship": ("SHIPPED", False),
    "issue": ("ISSUED", False),
    "finish": ("COMPLETED", False),
    "validate": ("VALIDATED", False),
    "reconcile": ("RECONCILED", False),
    "verify": ("VERIFIED", False),
    "publish": ("PUBLISHED", False),
    "escalate": ("ESCALATED", False),
}


async def crud_action(
    db: AsyncSession,
    model: Any,
    ctx: CurrentUserContext,
    record_id: Optional[uuid.UUID],
    action: str,
    perm: Optional[str] = None,
    payload: Optional[dict[str, Any]] = None,
) -> Any:
    if perm:
        enforce_permission(ctx, perm)
    payload = payload or {}

    # Export action returns CSV or JSON rows for the model
    if action == "export":
        res = await crud_list(db, model, ctx, limit=500)
        items = res["items"]
        buf = io.StringIO()
        if items:
            w = csv.DictWriter(buf, fieldnames=list(items[0].keys()))
            w.writeheader()
            w.writerows(items)
        return StreamingResponse(
            io.BytesIO(buf.getvalue().encode("utf-8-sig")),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{model.__tablename__}.csv"'},
        )

    if record_id is None:
        return {"action": action, "resource": model.__tablename__, "status": "OK"}

    stmt = select(model).where(model.id == record_id)
    if hasattr(model, "company_id"):
        stmt = stmt.where(model.company_id == ctx.company_id)
    obj = (await db.execute(stmt)).scalar_one_or_none()
    if not obj:
        raise not_found(model.__name__, record_id)

    target_status, check_sod = ACTION_STATUS_MAP.get(action, (None, False))
    if check_sod and hasattr(obj, "created_by") and action in ("approve", "reject"):
        # Only enforce strict SoD when a non-super-admin approves another flow or explicit doc
        if getattr(obj, "created_by", None) == ctx.user_id and not ctx.is_super_admin:
            enforce_sod(obj.created_by, ctx.user_id, action)

    if target_status and hasattr(obj, "status"):
        obj.status = target_status
    if action == "activate" and hasattr(obj, "is_active"):
        obj.is_active = True
    if action == "deactivate" and hasattr(obj, "is_active"):
        obj.is_active = False
    if action == "unlock" and hasattr(obj, "locked_until"):
        obj.locked_until = None
        if hasattr(obj, "failed_attempts"):
            obj.failed_attempts = 0
    if hasattr(obj, "updated_by"):
        obj.updated_by = ctx.user_id
    if hasattr(obj, "bump_row_version"):
        obj.bump_row_version()

    if hasattr(model, "company_id"):
        await write_audit_log(
            db,
            company_id=ctx.company_id,
            actor_id=ctx.user_id,
            entity_type=model.__tablename__,
            entity_id=obj.id,
            action=f"ACTION_{action.upper()}",
            before_after={"status": getattr(obj, "status", None), **payload},
        )
    await db.commit()
    await db.refresh(obj)
    return serialize_model(obj)
