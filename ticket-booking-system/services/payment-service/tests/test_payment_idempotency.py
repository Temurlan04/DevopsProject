from uuid import uuid4
from httpx import ASGITransport, AsyncClient
from jose import jwt
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.main as payment_main
from app.database import get_db
from shared.db import ServiceBase


def make_token(uid: str, role: str = "customer") -> str:
    return jwt.encode({"sub": uid, "role": role, "email": "u@test.com", "full_name": "User", "type": "access"}, "dev-access-secret-key-change-in-production-32chars", algorithm="HS256")


@pytest.mark.asyncio
async def test_webhook_idempotency_and_refund(monkeypatch):
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(ServiceBase.metadata.create_all)
    sf = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async def override_db():
        async with sf() as s:
            yield s

    uid = str(uuid4())
    bk_id = str(uuid4())

    async def fake_booking(_bid):
        return {"id": bk_id, "user_id": uid, "booking_reference": "BK-1234", "status": "pending", "total_amount": 52.50, "currency": "USD", "holder_email": "u@test.com"}

    monkeypatch.setattr(payment_main, "fetch_booking", fake_booking)
    app = payment_main.create_app()
    app.dependency_overrides[get_db] = override_db

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        h = {"Authorization": f"Bearer {make_token(uid)}"}
        p = await ac.post("/api/v1/payments", json={"booking_id": bk_id}, headers=h)
        assert p.status_code == 201
        tx = p.json()["data"]["transaction_id"]
        pid = p.json()["data"]["id"]

        wh_body = {"event_id": "evt_1", "provider": "mock", "transaction_id": tx, "status": "successful"}
        w1 = await ac.post("/api/v1/payments/webhook", json=wh_body)
        assert w1.json()["data"]["idempotent_replay"] is False
        w2 = await ac.post("/api/v1/payments/webhook", json=wh_body)
        assert w2.json()["data"]["idempotent_replay"] is True

        ref = await ac.post(f"/api/v1/payments/{pid}/refund", headers=h)
        assert ref.status_code == 200
        assert ref.json()["data"]["status"] == "refunded"

    await engine.dispose()
