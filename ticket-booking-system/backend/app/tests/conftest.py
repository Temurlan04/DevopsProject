from datetime import datetime, timedelta, timezone
from decimal import Decimal
import pytest
import pytest_asyncio
from fakeredis.aioredis import FakeRedis
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.redis import init_redis
from app.db.session import get_db
from app.main import create_app
from app.models import Event, EventStatus, Seat, SeatType, TicketCategory, User, UserRole, Venue


@pytest_asyncio.fixture
async def db_engine():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(db_engine):
    session_factory = async_sessionmaker(db_engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        yield session


@pytest_asyncio.fixture
async def client(db_engine):
    fake_redis = FakeRedis(decode_responses=True)
    init_redis(fake_redis)

    session_factory = async_sessionmaker(db_engine, class_=AsyncSession, expire_on_commit=False)

    async def override_get_db():
        async with session_factory() as session:
            yield session

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    await fake_redis.aclose()


@pytest_asyncio.fixture
async def seeded_data(db_session: AsyncSession):
    admin = User(full_name="Admin", email="admin@test.com", password_hash=hash_password("Pass123!"), role=UserRole.ADMIN, is_active=True, is_verified=True)
    organizer = User(full_name="Org", email="org@test.com", password_hash=hash_password("Pass123!"), role=UserRole.ORGANIZER, is_active=True, is_verified=True)
    customer = User(full_name="Cust", email="cust@test.com", password_hash=hash_password("Pass123!"), role=UserRole.CUSTOMER, is_active=True, is_verified=True)
    customer2 = User(full_name="Cust2", email="cust2@test.com", password_hash=hash_password("Pass123!"), role=UserRole.CUSTOMER, is_active=True, is_verified=True)
    db_session.add_all([admin, organizer, customer, customer2])
    await db_session.flush()

    venue = Venue(name="Test Arena", address="1 Main St", city="Tashkent", country="Uzbekistan", capacity=4)
    db_session.add(venue)
    await db_session.flush()

    seats = [
        Seat(venue_id=venue.id, section="Main", row_name="A", seat_number=str(i), seat_type=SeatType.STANDARD, position_x=i * 50, position_y=50)
        for i in range(1, 5)
    ]
    db_session.add_all(seats)
    await db_session.flush()

    now = datetime.now(timezone.utc)
    event = Event(
        organizer_id=organizer.id,
        venue_id=venue.id,
        title="Test Concert",
        slug="test-concert",
        description="Live concert test event description",
        category="Concert",
        start_datetime=now + timedelta(days=10),
        end_datetime=now + timedelta(days=10, hours=3),
        status=EventStatus.PUBLISHED,
    )
    db_session.add(event)
    await db_session.flush()

    cat = TicketCategory(
        event_id=event.id,
        name="Standard",
        seat_type=SeatType.STANDARD,
        price=Decimal("50.00"),
        currency="USD",
        quantity=4,
        sale_start=now - timedelta(days=1),
        sale_end=event.start_datetime,
    )
    db_session.add(cat)
    await db_session.commit()

    return {
        "admin": admin,
        "organizer": organizer,
        "customer": customer,
        "customer2": customer2,
        "admin_headers": {"Authorization": f"Bearer {create_access_token(str(admin.id), admin.role.value)}"},
        "org_headers": {"Authorization": f"Bearer {create_access_token(str(organizer.id), organizer.role.value)}"},
        "cust_headers": {"Authorization": f"Bearer {create_access_token(str(customer.id), customer.role.value)}"},
        "cust2_headers": {"Authorization": f"Bearer {create_access_token(str(customer2.id), customer2.role.value)}"},
        "venue": venue,
        "seats": seats,
        "event": event,
        "category": cat,
    }
