import asyncio
import logging
from datetime import date, datetime, timezone

from sqlalchemy import select

from app.db.session import AsyncSessionLocal
from app.modules.sales.models import SalesQuotation

logging.basicConfig(level=logging.INFO, format="%(asctime)s [WORKER] %(message)s")
logger = logging.getLogger("sme_erp.worker")


async def expire_quotations_job() -> int:
    """FR-055: Transition SENT quotations past valid_until to EXPIRED."""
    async with AsyncSessionLocal() as db:
        today = date.today()
        res = await db.execute(
            select(SalesQuotation).where(SalesQuotation.status == "SENT", SalesQuotation.valid_until < today)
        )
        expired = 0
        for qt in res.scalars().all():
            qt.status = "EXPIRED"
            expired += 1
        if expired:
            await db.commit()
        return expired


async def run_worker_loop() -> None:
    logger.info("SME-ERP Background Worker started (TZ=Asia/Phnom_Penh)")
    while True:
        try:
            count = await expire_quotations_job()
            if count:
                logger.info("Expired %d quotations", count)
        except Exception as exc:
            logger.exception("Worker iteration error: %s", exc)
        await asyncio.sleep(300)


if __name__ == "__main__":
    asyncio.run(run_worker_loop())
