import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.core.exceptions import bad_request, not_found
from app.core.rbac import CurrentUserContext, enforce_permission, enforce_sod
from app.db.session import get_db
from app.modules.admin.service import write_audit_log
from app.modules.approvals.models import AprInstance, AprRule

router = APIRouter(prefix="/approvals", tags=["M21 Approval Workflows & SoD"])


class ApprovalRuleCreate(BaseModel):
    document_type: str
    step_order: int = 1
    min_amount_base: Decimal = Decimal("0.0000")
    approver_role_code: str


class ApprovalSubmitRequest(BaseModel):
    document_type: str
    document_id: uuid.UUID
    document_no: str
    amount_base: Decimal = Decimal("0.0000")
    required_role_code: str = "FINANCE_MANAGER"


class ApprovalDecideRequest(BaseModel):
    decision: str  # APPROVE or REJECT
    notes: str = ""


@router.get("/rules")
async def list_rules(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "approvals.view")
    res = await db.execute(select(AprRule).where(AprRule.company_id == ctx.company_id))
    return [
        {
            "id": str(r.id),
            "document_type": r.document_type,
            "step_order": r.step_order,
            "min_amount_base": str(r.min_amount_base),
            "approver_role_code": r.approver_role_code,
        }
        for r in res.scalars().all()
    ]


@router.post("/rules", status_code=201)
async def create_rule(
    payload: ApprovalRuleCreate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "approvals.manage")
    rule = AprRule(
        company_id=ctx.company_id,
        document_type=payload.document_type,
        step_order=payload.step_order,
        min_amount_base=payload.min_amount_base,
        approver_role_code=payload.approver_role_code.upper(),
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(rule)
    await db.commit()
    return {"id": str(rule.id)}


@router.get("/pending")
async def list_pending(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "approvals.view")
    res = await db.execute(
        select(AprInstance).where(
            AprInstance.company_id == ctx.company_id,
            AprInstance.status == "PENDING_APPROVAL",
        )
    )
    return [
        {
            "id": str(i.id),
            "document_type": i.document_type,
            "document_id": str(i.document_id),
            "document_no": i.document_no,
            "amount_base": str(i.amount_base),
            "required_role_code": i.required_role_code,
            "submitted_by": str(i.submitted_by),
            "status": i.status,
        }
        for i in res.scalars().all()
    ]


@router.post("/submit", status_code=201)
async def submit_for_approval(
    payload: ApprovalSubmitRequest,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    inst = AprInstance(
        company_id=ctx.company_id,
        branch_id=ctx.active_branch_id,
        document_type=payload.document_type,
        document_id=payload.document_id,
        document_no=payload.document_no,
        amount_base=payload.amount_base,
        required_role_code=payload.required_role_code,
        submitted_by=ctx.user_id,
        status="PENDING_APPROVAL",
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(inst)
    await db.commit()
    return {"id": str(inst.id), "status": inst.status}


@router.post("/{instance_id}/decide")
async def decide_approval(
    instance_id: uuid.UUID,
    payload: ApprovalDecideRequest,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """BR-026 / AC-001: Enforce Segregation of Duties (created_by != approved_by)."""
    enforce_permission(ctx, "approvals.decide")
    res = await db.execute(
        select(AprInstance).where(AprInstance.id == instance_id, AprInstance.company_id == ctx.company_id)
    )
    inst = res.scalar_one_or_none()
    if not inst:
        raise not_found("Approval Instance", instance_id)
    if inst.status != "PENDING_APPROVAL":
        raise bad_request(f"Approval instance is already {inst.status}")

    decision = payload.decision.upper()
    if decision not in ("APPROVE", "REJECT"):
        raise bad_request("Decision must be APPROVE or REJECT")

    # Strict SoD check: creator/submitter cannot approve own document
    enforce_sod(inst.submitted_by, ctx.user_id, action=decision.lower())

    if decision == "REJECT" and not payload.notes.strip():
        raise bad_request("Rejection requires a mandatory reason note (FR-147)")

    inst.approved_by = ctx.user_id
    inst.decided_at = datetime.now(timezone.utc)
    inst.decision_notes = payload.notes
    inst.status = "APPROVED" if decision == "APPROVE" else "REJECTED"

    await write_audit_log(
        db,
        company_id=ctx.company_id,
        actor_id=ctx.user_id,
        entity_type="apr_instances",
        entity_id=inst.id,
        action=f"APPROVAL_{decision}",
        before_after={"document_type": inst.document_type, "document_no": inst.document_no, "status": inst.status},
    )
    await db.commit()
    return {"id": str(inst.id), "status": inst.status, "approved_by": str(inst.approved_by)}
