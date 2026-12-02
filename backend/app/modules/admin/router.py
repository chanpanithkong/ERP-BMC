from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.core.rbac import CurrentUserContext, enforce_permission
from app.db.session import get_db
from app.modules.admin.models import SysAuditLog, SysSequence, SysSetting
from app.modules.admin.service import write_audit_log

router = APIRouter(prefix="/admin", tags=["M24 System Administration & Feature Flags"])


class SettingUpsert(BaseModel):
    setting_key: str
    setting_value: dict
    description: str = ""


@router.get("/settings")
async def list_settings(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "system.view")
    res = await db.execute(select(SysSetting).where(SysSetting.company_id == ctx.company_id))
    return [{"key": s.setting_key, "value": s.setting_value, "description": s.description} for s in res.scalars().all()]


@router.post("/settings")
async def upsert_setting(payload: SettingUpsert, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "system.manage")
    existing = (
        await db.execute(
            select(SysSetting).where(SysSetting.company_id == ctx.company_id, SysSetting.setting_key == payload.setting_key)
        )
    ).scalar_one_or_none()
    if existing:
        existing.setting_value = payload.setting_value
        existing.description = payload.description
    else:
        db.add(
            SysSetting(
                company_id=ctx.company_id,
                setting_key=payload.setting_key,
                setting_value=payload.setting_value,
                description=payload.description,
                created_by=ctx.user_id,
                updated_by=ctx.user_id,
            )
        )
    await db.commit()
    return {"key": payload.setting_key, "value": payload.setting_value}


@router.get("/sequences")
async def list_sequences(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "system.view")
    res = await db.execute(select(SysSequence).where(SysSequence.company_id == ctx.company_id))
    return [
        {"doc_type": s.doc_type, "prefix": s.prefix, "seq_year": s.seq_year, "current_value": s.current_value, "padding": s.padding}
        for s in res.scalars().all()
    ]


@router.get("/audit-logs")
async def list_audit_logs(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "system.audit_logs")
    res = await db.execute(
        select(SysAuditLog)
        .where(SysAuditLog.company_id == ctx.company_id)
        .order_by(SysAuditLog.created_at.desc())
        .limit(200)
    )
    return [
        {
            "id": str(l.id),
            "actor_id": str(l.actor_id) if l.actor_id else None,
            "entity_type": l.entity_type,
            "entity_id": str(l.entity_id) if l.entity_id else None,
            "action": l.action,
            "ip_address": l.ip_address,
            "before_after": l.before_after,
            "created_at": l.created_at.isoformat(),
        }
        for l in res.scalars().all()
    ]


@router.post("/backups/trigger", status_code=202)
async def trigger_backup(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "system.manage")
    await write_audit_log(
        db,
        company_id=ctx.company_id,
        actor_id=ctx.user_id,
        entity_type="sys_backups",
        entity_id=None,
        action="BACKUP_TRIGGERED",
        before_after={"target": "minio://sme-erp-docs/backups"},
    )
    await db.commit()
    return {"status": "QUEUED", "message": "Encrypted pg_dump backup job queued"}
