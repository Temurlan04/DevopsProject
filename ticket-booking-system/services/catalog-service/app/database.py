import os
from collections.abc import AsyncGenerator
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.models import Event, EventStatus, Seat, SeatType, TicketCategory, Venue
from shared.db import ServiceBase

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+asyncpg://tbs_user:tbs_secret_password@localhost:5432/catalog_db")
engine = create_async_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

ORGANIZER_UUID = UUID("22222222-2222-2222-2222-222222222222")


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with SessionLocal() as session:
        yield session


async def init_and_seed_db() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(ServiceBase.metadata.create_all)

    async with SessionLocal() as session:
        if await session.scalar(select(Venue).where(Venue.name == "Grand Symphony Arena")):
            return
        venue = Venue(
            name="Grand Symphony Arena",
            address="45 Amir Temur Avenue",
            city="Tashkent",
            country="Uzbekistan",
            latitude=41.3111,
            longitude=69.2797,
            capacity=60,
            description="Modern indoor concert and conference hall with tiered seating and full accessibility.",
            image_url="https://images.unsplash.com/photo-1540039155733-5bb30b53aa14?w=1200",
        )
        session.add(venue)
        await session.flush()

        rows_config = [
            ("VIP Front", "A", SeatType.VIP, 0),
            ("Premium Floor", "B", SeatType.PREMIUM, 1),
            ("Premium Floor", "C", SeatType.PREMIUM, 2),
            ("Main Hall", "D", SeatType.STANDARD, 3),
            ("Main Hall", "E", SeatType.STANDARD, 4),
            ("Accessible & Balcony", "F", SeatType.STANDARD, 5),
        ]
        for section, row_name, stype, ridx in rows_config:
            for cidx in range(1, 11):
                eff = SeatType.DISABLED if (row_name == "F" and cidx in (1, 10)) else stype
                session.add(Seat(venue_id=venue.id, section=section, row_name=row_name, seat_number=str(cidx), seat_type=eff, position_x=float(cidx * 56), position_y=float((ridx + 1) * 56), is_active=True))

        now = datetime.now(timezone.utc)
        ev1 = Event(
            organizer_id=ORGANIZER_UUID, venue_id=venue.id,
            title="Symphony Under the Stars 2026", slug="symphony-under-the-stars-2026",
            description="An unforgettable evening of classical masterpieces and film scores performed live by an 80-piece orchestra.",
            category="Concert", image_url="https://images.unsplash.com/photo-1514525253161-7a46d19cd819?w=1200",
            start_datetime=now + timedelta(days=21), end_datetime=now + timedelta(days=21, hours=3),
            status=EventStatus.PUBLISHED, age_limit=6, language="English / Uzbek",
            terms_and_conditions="Doors open 45 minutes prior to start.",
        )
        ev2 = Event(
            organizer_id=ORGANIZER_UUID, venue_id=venue.id,
            title="Central Asia Tech Summit 2026", slug="central-asia-tech-summit-2026",
            description="Full-day developer and founder conference covering microservices, AI engineering, and fintech.",
            category="Conference", image_url="https://images.unsplash.com/photo-1505373877841-8d25f7d46678?w=1200",
            start_datetime=now + timedelta(days=35), end_datetime=now + timedelta(days=35, hours=8),
            status=EventStatus.PUBLISHED, age_limit=16, language="English",
            terms_and_conditions="Includes lunch and workshop access.",
        )
        ev3 = Event(
            organizer_id=ORGANIZER_UUID, venue_id=venue.id,
            title="Autumn Jazz & Acoustic Night", slug="autumn-jazz-acoustic-night",
            description="Intimate live jazz quartet showcase featuring international guest musicians.",
            category="Music", image_url="https://images.unsplash.com/photo-1511192336575-5a79af67a629?w=1200",
            start_datetime=now + timedelta(days=45), end_datetime=now + timedelta(days=45, hours=3),
            status=EventStatus.PENDING_APPROVAL, age_limit=12, language="English",
        )
        session.add_all([ev1, ev2, ev3])
        await session.flush()

        session.add_all([
            TicketCategory(event_id=ev1.id, name="VIP Front Row", description="Front row + lounge access", seat_type=SeatType.VIP, price=Decimal("150.00"), currency="USD", quantity=10, sale_start=now - timedelta(days=1), sale_end=ev1.start_datetime),
            TicketCategory(event_id=ev1.id, name="Premium Floor", description="Center floor seating", seat_type=SeatType.PREMIUM, price=Decimal("95.00"), currency="USD", quantity=20, sale_start=now - timedelta(days=1), sale_end=ev1.start_datetime),
            TicketCategory(event_id=ev1.id, name="Standard Admission", description="Main hall seating", seat_type=SeatType.STANDARD, price=Decimal("45.00"), currency="USD", quantity=28, sale_start=now - timedelta(days=1), sale_end=ev1.start_datetime),
            TicketCategory(event_id=ev1.id, name="Accessible Seating", description="Wheelchair accessible", seat_type=SeatType.DISABLED, price=Decimal("30.00"), currency="USD", quantity=2, sale_start=now - timedelta(days=1), sale_end=ev1.start_datetime),
            TicketCategory(event_id=ev2.id, name="VIP Executive Pass", description="Front row + speaker dinner", seat_type=SeatType.VIP, price=Decimal("220.00"), currency="USD", quantity=10, sale_start=now - timedelta(days=1), sale_end=ev2.start_datetime),
            TicketCategory(event_id=ev2.id, name="Premium Pass", description="Priority seating", seat_type=SeatType.PREMIUM, price=Decimal("120.00"), currency="USD", quantity=20, sale_start=now - timedelta(days=1), sale_end=ev2.start_datetime),
            TicketCategory(event_id=ev2.id, name="Standard Pass", description="Full conference access", seat_type=SeatType.STANDARD, price=Decimal("65.00"), currency="USD", quantity=30, sale_start=now - timedelta(days=1), sale_end=ev2.start_datetime),
            TicketCategory(event_id=ev3.id, name="Standard Jazz Ticket", description="General admission", seat_type=SeatType.STANDARD, price=Decimal("40.00"), currency="USD", quantity=60, sale_start=now - timedelta(days=1), sale_end=ev3.start_datetime),
        ])
        await session.commit()
