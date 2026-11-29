from datetime import datetime, timezone
from uuid import uuid4
from httpx import ASGITransport, AsyncClient
from jose import jwt

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import get_db
from app.main import create_app, issue_tickets_from_booking_payload
from shared.db import ServiceBase


def make_token(uid: str, role: str) -> str:
    return jwt.encode({"sub": uid, "role": role, "email": "x@test.com", "full_name": "Staff", "type": "access"}, "dev-access-secret-key-change-in-production-32chars", algorithm="HS256")


@pytest.mark.asyncio
async def test_ticket_issuance_pdf_and_single_use_validation():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(ServiceBase.metadata.create_all)
    sf = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async def override_db():
        async with sf() as s:
            yield s

    user_id = str(uuid4())
    event_id = str(uuid4())
    async with sf() as s:
        tickets = await issue_tickets_from_booking_payload(s, {
            "id": str(uuid4()), "user_id": user_id, "event_id": event_id,
            "booking_reference": "BK-9999", "event_title": "Microservices Live",
            "event_start_datetime": datetime.now(timezone.utc).isoformat(),
            "venue_name": "Arena", "venue_address": "1 St", "currency": "USD", "holder_name": "Alex",
            "items": [{"id": str(uuid4()), "seat_id": str(uuid4()), "section": "VIP", "row_name": "A", "seat_number": "1", "category_name": "VIP", "price": 150.0}],
        })
        t = tickets[0]

    app = create_app()
    app.dependency_overrides[get_db] = override_db

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        cust_h = {"Authorization": f"Bearer {make_token(user_id, 'customer')}"}
        org_h = {"Authorization": f"Bearer {make_token(str(uuid4()), 'organizer')}"}

        pdf = await ac.get(f"/api/v1/tickets/{t.id}/download", headers=cust_h)
        assert pdf.status_code == 200
        assert pdf.headers["content-type"] == "application/pdf"

        v1 = await ac.post("/api/v1/tickets/validate", json={"code": t.qr_code, "event_id": event_id, "mark_as_used": True}, headers=org_h)
        assert v1.json()["data"]["valid"] is True

        v2 = await ac.post("/api/v1/tickets/validate", json={"code": t.qr_code, "event_id": event_id, "mark_as_used": True}, headers=org_h)
        assert v2.json()["data"]["valid"] is False

    await engine.dispose()
