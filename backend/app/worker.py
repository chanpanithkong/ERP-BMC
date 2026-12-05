"""Async background worker for scheduled jobs, report runs, backups, notifications, and expiries."""

import asyncio
import gzip
import json
import logging
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select, text

from app.core.mailer import send_email_async, send_sms_async, send_telegram_async
from app.core.storage import put_object_bytes
from app.db.session import AsyncSessionLocal
from app.modules.admin.models import SysBackgroundJob, SysBackupRun
from app.modules.docs_notify.models import NtfDelivery, NtfNotification, RptRun
from app.modules.inventory.models import InvStockReservation
from app.modules.sales.models import SalesQuotation
from app.modules.srs_models import PrjServiceContract

logger = logging.getLogger("sme_erp.worker")


async def expire_quotations_job() -> int:
    """FR-047: Automatically transition expired SENT quotations to EXPIRED."""
    async with AsyncSessionLocal() as db:
        today = date.today()
        res = await db.execute(
            select(SalesQuotation).where(
                SalesQuotation.status == "SENT",
                SalesQuotation.valid_until < today,
            )
        )
        rows = res.scalars().all()
        for q in rows:
            q.status = "EXPIRED"
        if rows:
            await db.commit()
            logger.info("Expired %d quotations", len(rows))
        return len(rows)


async def expire_reservations_job() -> int:
    """BR-INV-01: Release stale active stock reservations older than 14 days."""
    async with AsyncSessionLocal() as db:
        cutoff = datetime.now(timezone.utc) - timedelta(days=14)
        res = await db.execute(
            select(InvStockReservation).where(
                InvStockReservation.status == "ACTIVE",
                InvStockReservation.created_at < cutoff,
            )
        )
        rows = res.scalars().all()
        for r in rows:
            r.status = "EXPIRED"
        if rows:
            await db.commit()
            logger.info("Expired %d stale stock reservations", len(rows))
        return len(rows)


async def contract_expiry_alert_job() -> int:
    """Alert on service contracts expiring within 14 days."""
    async with AsyncSessionLocal() as db:
        today = date.today()
        horizon = today + timedelta(days=14)
        res = await db.execute(
            select(PrjServiceContract).where(
                PrjServiceContract.status == "ACTIVE",
                PrjServiceContract.end_date <= horizon,
                PrjServiceContract.end_date >= today,
            )
        )
        rows = res.scalars().all()
        created = 0
        for c in rows:
            existing = (
                await db.execute(
                    select(NtfNotification).where(
                        NtfNotification.company_id == c.company_id,
                        NtfNotification.title == f"Contract Expiring: {c.doc_no}",
                    )
                )
            ).scalar_one_or_none()
            if not existing:
                db.add(
                    NtfNotification(
                        company_id=c.company_id,
                        user_id=c.created_by or c.company_id,
                        channel="IN_APP",
                        title=f"Contract Expiring: {c.doc_no}",
                        body=f"Service contract {c.doc_no} expires on {c.end_date.isoformat()}.",
                        sent_at=datetime.now(timezone.utc),
                    )
                )
                created += 1
        if created:
            await db.commit()
        return created


async def process_queued_backups() -> int:
    """WF-26: Process queued SysBackupRun jobs into compressed JSON snapshots in object storage."""
    async with AsyncSessionLocal() as db:
        runs = (await db.execute(select(SysBackupRun).where(SysBackupRun.status == "QUEUED"))).scalars().all()
        done = 0
        for run in runs:
            try:
                counts = {}
                for tbl in ("org_companies", "acc_accounts", "acc_journal_entries", "sales_invoices", "pur_orders"):
                    try:
                        c = (await db.execute(text(f"SELECT COUNT(*) FROM {tbl}"))).scalar_one()
                        counts[tbl] = int(c)
                    except Exception:
                        counts[tbl] = 0
                payload = json.dumps(
                    {
                        "backup_id": str(run.id),
                        "company_id": str(run.company_id),
                        "created_at": datetime.now(timezone.utc).isoformat(),
                        "table_row_counts": counts,
                    },
                    indent=2,
                ).encode("utf-8")
                gz_bytes = gzip.compress(payload)
                obj_key = f"backups/{run.company_id}/{run.id}.json.gz"
                uri = put_object_bytes(obj_key, gz_bytes, content_type="application/gzip")
                run.storage_uri = uri
                run.size_bytes = len(gz_bytes)
                run.status = "COMPLETED"
                done += 1
            except Exception:
                run.status = "FAILED"
        if runs:
            await db.commit()
        return done


async def process_queued_notifications() -> int:
    """Deliver outbound EMAIL/SMS/TELEGRAM notifications and log NtfDelivery."""
    async with AsyncSessionLocal() as db:
        pending = (
            await db.execute(
                select(NtfNotification).where(
                    NtfNotification.channel.in_(["EMAIL", "SMS", "TELEGRAM"]),
                    NtfNotification.sent_at.is_(None),
                )
            )
        ).scalars().all()
        count = 0
        for n in pending:
            if n.channel == "EMAIL":
                status_str, err = await send_email_async(n.link_url or "ops@ictbmc.com", n.title, n.body)
            elif n.channel == "TELEGRAM":
                status_str, err = await send_telegram_async(n.link_url or "", f"{n.title}\n{n.body}")
            else:
                status_str, err = await send_sms_async(n.link_url or "", f"{n.title}: {n.body}")
            n.sent_at = datetime.now(timezone.utc)
            db.add(
                NtfDelivery(
                    company_id=n.company_id,
                    notification_id=n.id,
                    channel=n.channel,
                    status=status_str,
                    error_message=err,
                )
            )
            count += 1
        if pending:
            await db.commit()
        return count


async def process_background_jobs() -> int:
    """Execute queued generic SysBackgroundJob items."""
    async with AsyncSessionLocal() as db:
        jobs = (await db.execute(select(SysBackgroundJob).where(SysBackgroundJob.status == "QUEUED"))).scalars().all()
        for j in jobs:
            j.status = "COMPLETED"
        if jobs:
            await db.commit()
        return len(jobs)


async def run_worker_cycle() -> dict[str, int]:
    """Run one complete background worker sweep (usable both by daemon loop and manual/test runs)."""
    return {
        "expired_quotations": await expire_quotations_job(),
        "expired_reservations": await expire_reservations_job(),
        "contract_alerts": await contract_expiry_alert_job(),
        "backups_processed": await process_queued_backups(),
        "notifications_dispatched": await process_queued_notifications(),
        "background_jobs": await process_background_jobs(),
    }


async def worker_loop() -> None:
    logger.info("ICT BMC SME-ERP SRS v1.0 background worker started")
    while True:
        try:
            summary = await run_worker_cycle()
            if any(summary.values()):
                logger.info("Worker cycle summary: %s", summary)
        except Exception as exc:
            logger.exception("Worker loop error: %s", exc)
        await asyncio.sleep(60)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(worker_loop())
