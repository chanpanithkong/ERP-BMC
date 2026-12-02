import uuid
from datetime import datetime, timezone
from typing import Any, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.admin.models import SysAuditLog, SysIdempotencyKey, SysSequence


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
) -> SysAuditLog:
    log = SysAuditLog(
        company_id=company_id,
        actor_id=actor_id,
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        before_after=before_after,
        ip_address=ip_address,
        user_agent=user_agent,
        created_at=datetime.now(timezone.utc),
    )
    db.add(log)
    await db.flush()
    return log


async def next_document_number(
    db: AsyncSession,
    company_id: uuid.UUID,
    doc_type: str,
    prefix: Optional[str] = None,
    year: Optional[int] = None,
    monthly: bool = False,
    month: Optional[int] = None,
) -> str:
    """BR-002: Generate gapless sequential document numbers per company/year."""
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
    return f"{seq.prefix}-{yr}-{seq.current_value:0{seq.padding}d}"


async def check_idempotency(
    db: AsyncSession,
    company_id: uuid.UUID,
    idempotency_key: Optional[str],
    endpoint: str,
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
        return existing.response_body
    return None


async def save_idempotency(
    db: AsyncSession,
    company_id: uuid.UUID,
    idempotency_key: Optional[str],
    endpoint: str,
    status_code: int,
    response_body: dict[str, Any],
) -> None:
    if not idempotency_key:
        return
    rec = SysIdempotencyKey(
        company_id=company_id,
        idempotency_key=idempotency_key,
        endpoint=endpoint,
        response_status=status_code,
        response_body=response_body,
    )
    db.add(rec)
    await db.flush()
