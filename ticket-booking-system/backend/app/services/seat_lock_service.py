from typing import Iterable
from uuid import UUID

from app.core.config import settings
from app.db.redis import get_redis_client


def _seat_lock_key(event_id: UUID, seat_id: UUID) -> str:
    return f"seat_lock:{event_id}:{seat_id}"


async def acquire_seat_locks(
    event_id: UUID,
    seat_ids: Iterable[UUID],
    booking_ref: str,
    ttl_seconds: int | None = None,
) -> bool:
    """Atomically attempt to lock all selected seats in Redis. Releases any acquired locks on failure."""
    ttl = ttl_seconds or settings.BOOKING_LOCK_TTL_SECONDS
    acquired: list[str] = []
    try:
        redis = get_redis_client()
        for sid in seat_ids:
            key = _seat_lock_key(event_id, sid)
            ok = await redis.set(key, booking_ref, nx=True, ex=ttl)
            if not ok:
                if acquired:
                    await redis.delete(*acquired)
                return False
            acquired.append(key)
        return True
    except Exception:
        # Fallback cleanly to PostgreSQL row-level locking + partial unique index if Redis is offline
        return True


async def release_seat_locks(event_id: UUID, seat_ids: Iterable[UUID]) -> None:
    try:
        redis = get_redis_client()
        keys = [_seat_lock_key(event_id, sid) for sid in seat_ids]
        if keys:
            await redis.delete(*keys)
    except Exception:
        return


async def get_locked_seat_ids(event_id: UUID, seat_ids: Iterable[UUID]) -> set[UUID]:
    locked: set[UUID] = set()
    seat_list = list(seat_ids)
    if not seat_list:
        return locked
    try:
        redis = get_redis_client()
        keys = [_seat_lock_key(event_id, sid) for sid in seat_list]
        values = await redis.mget(keys)
        for sid, val in zip(seat_list, values):
            if val is not None:
                locked.add(sid)
    except Exception:
        pass
    return locked
