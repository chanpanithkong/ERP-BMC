import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import unprocessable
from app.core.security import compute_audit_row_hash
from app.db.base import DEFAULT_TENANT_ID
from app.modules.admin.models import SysAuditLog, SysIdempotencyKey, SysSequence


def _iso_utc(dt: datetime) -> str:
    aware = dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    return aware.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


async def write_audit_log(
    db: AsyncSession,
    *,
    company_id: Optional[uuid.UUID],
    actor_id: Optional[uuid.UUID],
    entity_type: str,
    entity_id: Optional[uuid.UUID],
    action: str,
    before_after: Optional[dict[str, Any]] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
    tenant_id: Optional[uuid.UUID] = DEFAULT_TENANT_ID,
) -> SysAuditLog:
    now = datetime.now(timezone.utc)
    # Chain onto most recent audit log entry for this company/global scope
    last_stmt = select(SysAuditLog.row_hash).order_by(SysAuditLog.created_at.desc()).limit(1)
    if company_id:
        last_stmt = (
            select(SysAuditLog.row_hash)
            .where(SysAuditLog.company_id == company_id)
            .order_by(SysAuditLog.created_at.desc())
            .limit(1)
        )
    last_hash = (await db.execute(last_stmt)).scalar_one_or_none() or "GENESIS"

    payload_for_hash = {
        "company_id": str(company_id) if company_id else None,
        "actor_id": str(actor_id) if actor_id else None,
        "entity_type": entity_type,
        "entity_id": str(entity_id) if entity_id else None,
        "action": action,
        "before_after": before_after,
        "created_at": _iso_utc(now),
    }
    row_hash = compute_audit_row_hash(last_hash, payload_for_hash)

    log = SysAuditLog(
        tenant_id=tenant_id,
        company_id=company_id,
        actor_id=actor_id,
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        before_after=before_after,
        ip_address=ip_address,
        user_agent=user_agent,
        prev_hash=last_hash,
        row_hash=row_hash,
        created_at=now,
    )
    db.add(log)
    await db.flush()
    return log


async def verify_audit_chain(db: AsyncSession, company_id: uuid.UUID) -> dict[str, Any]:
    """SRS M02 / TS-010: Verify SHA-256 hash chain integrity of audit_logs."""
    rows = (
        await db.execute(
            select(SysAuditLog)
            .where(SysAuditLog.company_id == company_id)
            .order_by(SysAuditLog.created_at.asc())
        )
    ).scalars().all()

    checked = 0
    broken: list[str] = []
    for row in rows:
        if not row.row_hash:
            continue
        checked += 1
        prev = row.prev_hash or "GENESIS"
        expected = compute_audit_row_hash(
            prev,
            {
                "company_id": str(row.company_id) if row.company_id else None,
                "actor_id": str(row.actor_id) if row.actor_id else None,
                "entity_type": row.entity_type,
                "entity_id": str(row.entity_id) if row.entity_id else None,
                "action": row.action,
                "before_after": row.before_after,
                "created_at": _iso_utc(row.created_at),
            },
        )
        if expected != row.row_hash:
            broken.append(str(row.id))

    return {
        "valid": len(broken) == 0,
        "checked_entries": checked,
        "total_entries": len(rows),
        "broken_ids": broken,
    }


async def next_document_number(
    db: AsyncSession,
    company_id: uuid.UUID,
    doc_type: str,
    prefix: Optional[str] = None,
    year: Optional[int] = None,
    monthly: bool = False,
    month: Optional[int] = None,
    branch_code: Optional[str] = None,
    company_code: Optional[str] = None,
) -> str:
    """BR-002 / Appendix G: Generate gapless sequential document numbers per company/year."""
    now = datetime.now(timezone.utc)
    yr = year or now.year
    mo = month or now.month
    pfx = prefix or doc_type

    stmt = (
        select(SysSequence)
        .where(
            SysSequence.company_id == company_id,
            SysSequence.doc_type == doc_type,
            SysSequence.seq_year == yr,
        )
        .with_for_update()
    )
    res = await db.execute(stmt)
    seq = res.scalar_one_or_none()
    if not seq:
        seq = SysSequence(
            company_id=company_id,
            doc_type=doc_type,
            prefix=pfx,
            seq_year=yr,
            current_value=0,
            padding=5,
        )
        db.add(seq)
        await db.flush()

    seq.current_value += 1
    await db.flush()
    if monthly:
        return f"{seq.prefix}-{yr}-{mo:02d}" if seq.current_value == 1 else f"{seq.prefix}-{yr}-{mo:02d}-{seq.current_value:02d}"
    if company_code and branch_code:
        return f"{company_code}-{branch_code}-{seq.prefix}-{yr}-{seq.current_value:0{seq.padding}d}"
    return f"{seq.prefix}-{yr}-{seq.current_value:0{seq.padding}d}"


def hash_request_payload(payload: Any) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


async def check_idempotency(
    db: AsyncSession,
    company_id: uuid.UUID,
    idempotency_key: Optional[str],
    endpoint: str,
    request_payload: Any = None,
) -> Optional[dict[str, Any]]:
    if not idempotency_key:
        return None
    res = await db.execute(
        select(SysIdempotencyKey).where(
            SysIdempotencyKey.company_id == company_id,
            SysIdempotencyKey.idempotency_key == idempotency_key,
            SysIdempotencyKey.endpoint == endpoint,
        )
    )
    existing = res.scalar_one_or_none()
    if existing:
        if request_payload is not None and existing.request_hash:
            incoming_hash = hash_request_payload(request_payload)
            if incoming_hash != existing.request_hash:
                raise unprocessable(
                    "Idempotency-Key reused with a different request payload",
                    code="IDEMPOTENCY_KEY_REUSED",
                )
        return existing.response_body
    return None


async def save_idempotency(
    db: AsyncSession,
    company_id: uuid.UUID,
    idempotency_key: Optional[str],
    endpoint: str,
    status_code: int,
    response_body: dict[str, Any],
    request_payload: Any = None,
) -> None:
    if not idempotency_key:
        return
    req_hash = hash_request_payload(request_payload) if request_payload is not None else None
    rec = SysIdempotencyKey(
        company_id=company_id,
        idempotency_key=idempotency_key,
        endpoint=endpoint,
        request_hash=req_hash,
        response_status=status_code,
        response_body=response_body,
    )
    db.add(rec)
    await db.flush()
