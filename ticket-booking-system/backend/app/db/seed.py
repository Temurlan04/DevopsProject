import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import AsyncSessionLocal
from app.models import Event, EventStatus, Seat, SeatType, TicketCategory, User, UserRole, Venue


async def seed_database() -> None:
    async with AsyncSessionLocal() as session:
        existing_admin = await session.scalar(select(User).where(User.email == "admin@ticketbooking.local"))
        if existing_admin:
            print("Database already seeded.")
            return

        admin = User(
            full_name="System Admin",
            email="admin@ticketbooking.local",
            phone_number="+998901000001",
            password_hash=hash_password("Admin@12345"),
            role=UserRole.ADMIN,
            is_active=True,
            is_verified=True,
        )
        organizer = User(
            full_name="Humo Live Events",
            email="organizer@ticketbooking.local",
            phone_number="+998901000002",
            password_hash=hash_password("Organizer@12345"),
            role=UserRole.ORGANIZER,
            is_active=True,
            is_verified=True,
        )
        customer = User(
            full_name="Alexey Karimov",
            email="customer@ticketbooking.local",
            phone_number="+998901000003",
            password_hash=hash_password("Customer@12345"),
            role=UserRole.CUSTOMER,
            is_active=True,
            is_verified=True,
        )
        session.add_all([admin, organizer, customer])
        await session.flush()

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
        seats = []
        for section, row_name, seat_type, row_idx in rows_config:
            for col_idx in range(1, 11):
                effective_type = SeatType.DISABLED if (row_name == "F" and col_idx in (1, 10)) else seat_type
                seats.append(
                    Seat(
                        venue_id=venue.id,
                        section=section,
                        row_name=row_name,
                        seat_number=str(col_idx),
                        seat_type=effective_type,
                        position_x=float(col_idx * 56),
                        position_y=float((row_idx + 1) * 56),
                        is_active=True,
                    )
                )
        session.add_all(seats)
        await session.flush()

        now = datetime.now(timezone.utc)
        event_1 = Event(
            organizer_id=organizer.id,
            venue_id=venue.id,
            title="Symphony Under the Stars 2026",
            slug="symphony-under-the-stars-2026",
            description="An unforgettable evening of classical masterpieces and cinema soundtracks performed live by an 80-piece orchestra.",
            category="Concert",
            image_url="https://images.unsplash.com/photo-1514525253161-7a46d19cd819?w=1200",
            start_datetime=now + timedelta(days=21),
            end_datetime=now + timedelta(days=21, hours=3),
            status=EventStatus.PUBLISHED,
            age_limit=6,
            language="English / Uzbek",
            terms_and_conditions="Doors open 45 minutes prior to start. Refunds accepted up to 24 hours before the event.",
        )
        event_2 = Event(
            organizer_id=organizer.id,
            venue_id=venue.id,
            title="Central Asia Tech Summit 2026",
            slug="central-asia-tech-summit-2026",
            description="Full-day developer and founder conference covering AI engineering, distributed backends, and fintech.",
            category="Conference",
            image_url="https://images.unsplash.com/photo-1505373877841-8d25f7d46678?w=1200",
            start_datetime=now + timedelta(days=35),
            end_datetime=now + timedelta(days=35, hours=8),
            status=EventStatus.PUBLISHED,
            age_limit=16,
            language="English",
            terms_and_conditions="Includes lunch and workshop access.",
        )
        event_3 = Event(
            organizer_id=organizer.id,
            venue_id=venue.id,
            title="Autumn Jazz & Acoustic Night",
            slug="autumn-jazz-acoustic-night",
            description="Intimate live jazz quartet showcase featuring international guest musicians.",
            category="Music",
            image_url="https://images.unsplash.com/photo-1511192336575-5a79af67a629?w=1200",
            start_datetime=now + timedelta(days=45),
            end_datetime=now + timedelta(days=45, hours=3),
            status=EventStatus.PENDING_APPROVAL,
            age_limit=12,
            language="English",
            terms_and_conditions="Standard venue policy applies.",
        )
        session.add_all([event_1, event_2, event_3])
        await session.flush()

        categories = [
            TicketCategory(event_id=event_1.id, name="VIP Front Row", description="Front row + lounge access", seat_type=SeatType.VIP, price=Decimal("150.00"), currency="USD", quantity=10, sale_start=now - timedelta(days=1), sale_end=event_1.start_datetime, is_active=True),
            TicketCategory(event_id=event_1.id, name="Premium Floor", description="Center floor seating", seat_type=SeatType.PREMIUM, price=Decimal("95.00"), currency="USD", quantity=20, sale_start=now - timedelta(days=1), sale_end=event_1.start_datetime, is_active=True),
            TicketCategory(event_id=event_1.id, name="Standard Admission", description="Main hall seating", seat_type=SeatType.STANDARD, price=Decimal("45.00"), currency="USD", quantity=28, sale_start=now - timedelta(days=1), sale_end=event_1.start_datetime, is_active=True),
            TicketCategory(event_id=event_1.id, name="Accessible Seating", description="Wheelchair accessible", seat_type=SeatType.DISABLED, price=Decimal("30.00"), currency="USD", quantity=2, sale_start=now - timedelta(days=1), sale_end=event_1.start_datetime, is_active=True),
            TicketCategory(event_id=event_2.id, name="VIP Executive Pass", description="Front row + speaker dinner", seat_type=SeatType.VIP, price=Decimal("220.00"), currency="USD", quantity=10, sale_start=now - timedelta(days=1), sale_end=event_2.start_datetime, is_active=True),
            TicketCategory(event_id=event_2.id, name="Premium Pass", description="Priority seating + workshops", seat_type=SeatType.PREMIUM, price=Decimal("120.00"), currency="USD", quantity=20, sale_start=now - timedelta(days=1), sale_end=event_2.start_datetime, is_active=True),
            TicketCategory(event_id=event_2.id, name="Standard Pass", description="Full conference access", seat_type=SeatType.STANDARD, price=Decimal("65.00"), currency="USD", quantity=30, sale_start=now - timedelta(days=1), sale_end=event_2.start_datetime, is_active=True),
            TicketCategory(event_id=event_3.id, name="Standard Jazz Ticket", description="General seated admission", seat_type=SeatType.STANDARD, price=Decimal("40.00"), currency="USD", quantity=60, sale_start=now - timedelta(days=1), sale_end=event_3.start_datetime, is_active=True),
        ]
        session.add_all(categories)
        await session.commit()
        print("Seeded database successfully.")


if __name__ == "__main__":
    asyncio.run(seed_database())
