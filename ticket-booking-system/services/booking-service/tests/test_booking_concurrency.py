import asyncio
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fakeredis.aioredis import FakeRedis
from httpx import ASGITransport, AsyncClient
from jose import jwt
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.main as booking_main
from app.database import get_db
from shared.db import ServiceBase


def make_token(uid: str, role: str = "customer") -> str:
    return jwt.encode({"sub": uid, "role": role, "email": f"{uid}@test.com", "full_name": "Tester", "type": "access"}, "dev-access-secret-key-change-in-production-32chars", algorithm="HS256")


@pytest.mark.asyncio
async def test_concurrent_seat_lock_prevents_double_booking(monkeypatch):
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(ServiceBase.metadata.create_all)
    sf = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async def override_db():
        async with sf() as s:
            yield s

    event_id = uuid4()
    seat_id = uuid4()
    cat_id = uuid4()

    async def fake_catalog(_eid):
        return {
            "event": {"id": str(event_id), "title": "Concert", "slug": "concert", "status": "published", "start_datetime": (datetime.now(timezone.utc) + timedelta(days=5)).isoformat(), "venue_name": "Arena", "venue_address": "1 St"},
            "seats": {str(seat_id): {"id": str(seat_id), "section": "Main", "row_name": "A", "seat_number": "1", "seat_type": "standard", "is_active": True}},
            "ticket_categories": [{"id": str(cat_id), "name": "Standard", "seat_type": "standard", "price": "50.00", "currency": "USD", "is_active": True}],
        }

    booking_main.redis_client = FakeRedis(decode_responses=True)
    monkeypatch.setattr(booking_main, "fetch_catalog_context", fake_catalog)

    app = booking_main.create_app()
    app.dependency_overrides[get_db] = override_db

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        h1 = {"Authorization": f"Bearer {make_token(str(uuid4()))}"}
        h2 = {"Authorization": f"Bearer {make_token(str(uuid4()))}"}
        payload = {"event_id": str(event_id), "seats": [{"seat_id": str(seat_id)}]}
        r1, r2 = await asyncio.gather(
            ac.post("/api/v1/bookings", json=payload, headers=h1),
            ac.post("/api/v1/bookings", json=payload, headers=h2),
        )
        assert sorted([r1.status_code, r2.status_code]) == [201, 409]

    await booking_main.redis_client.aclose()
    await engine.dispose()
