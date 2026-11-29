import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import get_db
from app.main import create_app
from shared.db import ServiceBase

@pytest.mark.asyncio
async def test_auth_register_login_and_me():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(ServiceBase.metadata.create_all)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    
    async def override_db():
        async with session_factory() as s:
            yield s

    app = create_app()
    app.dependency_overrides[get_db] = override_db

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        reg = await ac.post("/api/v1/auth/register", json={"full_name": "Usmon", "email": "usmon@test.com", "password": "Password123"})
        assert reg.status_code == 201
        token = reg.json()["data"]["access_token"]

        me = await ac.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert me.status_code == 200
        assert me.json()["data"]["email"] == "usmon@test.com"
    await engine.dispose()
