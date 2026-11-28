import os
from collections.abc import AsyncGenerator
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.models import User, UserRole
from app.security import hash_password
from shared.db import ServiceBase

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+asyncpg://tbs_user:tbs_secret_password@localhost:5432/auth_db")
engine = create_async_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

# Deterministic demo user UUIDs shared with catalog-service seeding
ADMIN_UUID = UUID("11111111-1111-1111-1111-111111111111")
ORGANIZER_UUID = UUID("22222222-2222-2222-2222-222222222222")
CUSTOMER_UUID = UUID("33333333-3333-3333-3333-333333333333")


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with SessionLocal() as session:
        yield session


async def init_and_seed_db() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(ServiceBase.metadata.create_all)

    async with SessionLocal() as session:
        if await session.scalar(select(User).where(User.email == "admin@ticketbooking.local")):
            return
        session.add_all([
            User(id=ADMIN_UUID, full_name="System Admin", email="admin@ticketbooking.local", phone_number="+998901000001", password_hash=hash_password("Admin@12345"), role=UserRole.ADMIN, is_active=True, is_verified=True),
            User(id=ORGANIZER_UUID, full_name="Humo Live Events", email="organizer@ticketbooking.local", phone_number="+998901000002", password_hash=hash_password("Organizer@12345"), role=UserRole.ORGANIZER, is_active=True, is_verified=True),
            User(id=CUSTOMER_UUID, full_name="Alexey Karimov", email="customer@ticketbooking.local", phone_number="+998901000003", password_hash=hash_password("Customer@12345"), role=UserRole.CUSTOMER, is_active=True, is_verified=True),
        ])
        await session.commit()
