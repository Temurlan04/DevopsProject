import asyncio
import logging

from app.db.session import AsyncSessionLocal
from app.services.booking_service import expire_stale_bookings_for_event
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


async def _run_expiration() -> int:
    async with AsyncSessionLocal() as db:
        count = await expire_stale_bookings_for_event(db)
        await db.commit()
        return count


@celery_app.task(name="app.workers.tasks.booking_tasks.expire_pending_bookings_task")
def expire_pending_bookings_task() -> int:
    count = asyncio.run(_run_expiration())
    if count:
        logger.info(f"Expired {count} stale pending bookings.")
    return count
