import secrets
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.models.booking import Booking, BookingItem, BookingStatus
from app.models.event import Event, EventStatus
from app.models.seat import Seat
from app.models.ticket import Ticket, TicketStatus
from app.models.ticket_category import TicketCategory
from app.models.user import User, UserRole
from app.schemas.booking import BookingCreate, BookingItemOut, BookingOut
from app.services.email.service import email_service
from app.services.seat_lock_service import acquire_seat_locks, release_seat_locks


def _generate_booking_reference() -> str:
    return f"BK-{secrets.token_hex(4).upper()}"


def _generate_ticket_code() -> str:
    return f"TCK-{secrets.token_hex(5).upper()}"


async def expire_stale_bookings_for_event(db: AsyncSession, event_id: UUID | None = None) -> int:
    now = datetime.now(timezone.utc)
    query = select(Booking).options(selectinload(Booking.items)).where(
        Booking.status == BookingStatus.PENDING,
        Booking.expires_at <= now,
    )
    if event_id is not None:
        query = query.where(Booking.event_id == event_id)

    stale = (await db.scalars(query)).all()
    for booking in stale:
        booking.status = BookingStatus.EXPIRED
        seat_ids = []
        for item in booking.items:
            item.is_active_reservation = False
            seat_ids.append(item.seat_id)
        await release_seat_locks(booking.event_id, seat_ids)

    if stale:
        await db.flush()
    return len(stale)


async def create_booking(db: AsyncSession, user: User, payload: BookingCreate) -> Booking:
    event = await db.scalar(
        select(Event)
        .options(selectinload(Event.ticket_categories), selectinload(Event.venue))
        .where(Event.id == payload.event_id, Event.deleted_at.is_(None))
    )
    if not event:
        raise NotFoundError("Event not found.")
    if event.status != EventStatus.PUBLISHED:
        raise BadRequestError("This event is not currently open for booking.")

    # Release any expired holds on this event before availability check
    await expire_stale_bookings_for_event(db, event.id)

    requested_seat_ids = [s.seat_id for s in payload.seats]
    if len(set(requested_seat_ids)) != len(requested_seat_ids):
        raise BadRequestError("Duplicate seats selected.")

    # Acquire temporary Redis lock first for fast contention rejection
    booking_ref = _generate_booking_reference()
    lock_acquired = await acquire_seat_locks(event.id, requested_seat_ids, booking_ref)
    if not lock_acquired:
        raise ConflictError("One or more selected seats are currently reserved by another customer.")

    try:
        # Lock seat rows in deterministic order inside PostgreSQL transaction to prevent deadlocks
        sorted_ids = sorted(requested_seat_ids, key=str)
        seat_stmt = select(Seat).where(Seat.id.in_(sorted_ids), Seat.venue_id == event.venue_id).order_by(Seat.id)
        if db.bind and db.bind.dialect.name == "postgresql":
            seat_stmt = seat_stmt.with_for_update()

        seats = (await db.scalars(seat_stmt)).all()
        seat_map = {s.id: s for s in seats}
        if len(seat_map) != len(requested_seat_ids):
            raise BadRequestError("One or more seats do not belong to this event's venue.")

        for s in seats:
            if not s.is_active:
                raise BadRequestError(f"Seat {s.row_name}{s.seat_number} is disabled and cannot be booked.")

        # Check active reservations in DB inside transaction
        existing_active = (
            await db.scalars(
                select(BookingItem).where(
                    BookingItem.event_id == event.id,
                    BookingItem.seat_id.in_(requested_seat_ids),
                    BookingItem.is_active_reservation.is_(True),
                )
            )
        ).all()
        if existing_active:
            raise ConflictError("One or more selected seats are already reserved or sold.")

        # Match ticket categories
        categories_by_id = {c.id: c for c in event.ticket_categories if c.is_active}
        categories_by_type = {c.seat_type: c for c in event.ticket_categories if c.is_active}
        default_category = next((c for c in event.ticket_categories if c.is_active), None)
        if not default_category:
            raise BadRequestError("No active ticket categories available for this event.")

        subtotal = Decimal("0.00")
        currency = default_category.currency
        items_to_create: list[BookingItem] = []

        for sel in payload.seats:
            seat = seat_map[sel.seat_id]
            if sel.ticket_category_id:
                cat = categories_by_id.get(sel.ticket_category_id)
                if not cat:
                    raise BadRequestError("Invalid ticket category selected.")
            else:
                cat = categories_by_type.get(seat.seat_type, default_category)

            subtotal += cat.price
            currency = cat.currency
            items_to_create.append(
                BookingItem(
                    event_id=event.id,
                    seat_id=seat.id,
                    ticket_category_id=cat.id,
                    price=cat.price,
                    ticket_code=_generate_ticket_code(),
                    is_active_reservation=True,
                )
            )

        service_fee = (subtotal * Decimal(str(settings.SERVICE_FEE_PERCENT)) / Decimal("100")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        total_amount = subtotal + service_fee
        expires_at = datetime.now(timezone.utc) + timedelta(seconds=settings.BOOKING_LOCK_TTL_SECONDS)

        booking = Booking(
            user_id=user.id,
            event_id=event.id,
            booking_reference=booking_ref,
            status=BookingStatus.PENDING,
            subtotal=subtotal,
            discount_amount=Decimal("0.00"),
            service_fee=service_fee,
            total_amount=total_amount,
            currency=currency,
            expires_at=expires_at,
        )
        db.add(booking)
        await db.flush()

        for item in items_to_create:
            item.booking_id = booking.id
            db.add(item)

        await db.commit()
    except IntegrityError:
        await db.rollback()
        await release_seat_locks(event.id, requested_seat_ids)
        raise ConflictError("One or more selected seats were just taken by another user.")
    except Exception:
        await db.rollback()
        await release_seat_locks(event.id, requested_seat_ids)
        raise

    return await get_booking_with_relations(db, booking.id)


async def get_booking_with_relations(db: AsyncSession, booking_id: UUID) -> Booking:
    booking = await db.scalar(
        select(Booking)
        .options(
            selectinload(Booking.items).selectinload(BookingItem.seat),
            selectinload(Booking.items).selectinload(BookingItem.ticket_category),
            selectinload(Booking.event).selectinload(Event.venue),
            selectinload(Booking.user),
        )
        .where(Booking.id == booking_id)
    )
    if not booking:
        raise NotFoundError("Booking not found.")
    return booking


async def cancel_booking(db: AsyncSession, booking_id: UUID, actor: User) -> Booking:
    booking = await get_booking_with_relations(db, booking_id)
    if actor.role == UserRole.CUSTOMER and booking.user_id != actor.id:
        raise ForbiddenError("You can only cancel your own bookings.")
    if booking.status in (BookingStatus.CANCELLED, BookingStatus.EXPIRED, BookingStatus.REFUNDED):
        raise BadRequestError(f"Booking cannot be cancelled from status '{booking.status.value}'.")

    booking.status = BookingStatus.CANCELLED
    booking.cancelled_at = datetime.now(timezone.utc)
    seat_ids = []
    for item in booking.items:
        item.is_active_reservation = False
        seat_ids.append(item.seat_id)

    # Cancel issued tickets if booking was confirmed
    tickets = (await db.scalars(select(Ticket).where(Ticket.booking_id == booking.id))).all()
    for t in tickets:
        if t.status == TicketStatus.VALID:
            t.status = TicketStatus.CANCELLED
            t.cancelled_at = datetime.now(timezone.utc)

    await db.commit()
    await release_seat_locks(booking.event_id, seat_ids)

    if booking.user:
        await email_service.send_template(
            booking.user.email,
            f"Booking {booking.booking_reference} Cancelled",
            "booking_cancellation.html",
            {"booking_reference": booking.booking_reference},
        )
    return await get_booking_with_relations(db, booking.id)


async def expire_booking(db: AsyncSession, booking_id: UUID) -> Booking:
    booking = await get_booking_with_relations(db, booking_id)
    if booking.status != BookingStatus.PENDING:
        raise BadRequestError("Only pending bookings can be expired.")

    booking.status = BookingStatus.EXPIRED
    seat_ids = []
    for item in booking.items:
        item.is_active_reservation = False
        seat_ids.append(item.seat_id)

    await db.commit()
    await release_seat_locks(booking.event_id, seat_ids)

    if booking.user:
        await email_service.send_template(
            booking.user.email,
            f"Booking {booking.booking_reference} Expired",
            "booking_expiration.html",
            {"booking_reference": booking.booking_reference},
        )
    return await get_booking_with_relations(db, booking.id)


def serialize_booking(booking: Booking) -> BookingOut:
    items_out = [
        BookingItemOut(
            id=item.id,
            seat_id=item.seat_id,
            ticket_category_id=item.ticket_category_id,
            price=item.price,
            ticket_code=item.ticket_code,
            section=item.seat.section if item.seat else None,
            row_name=item.seat.row_name if item.seat else None,
            seat_number=item.seat.seat_number if item.seat else None,
            category_name=item.ticket_category.name if item.ticket_category else None,
        )
        for item in booking.items
    ]
    return BookingOut(
        id=booking.id,
        user_id=booking.user_id,
        event_id=booking.event_id,
        booking_reference=booking.booking_reference,
        status=booking.status,
        subtotal=booking.subtotal,
        discount_amount=booking.discount_amount,
        service_fee=booking.service_fee,
        total_amount=booking.total_amount,
        currency=booking.currency,
        expires_at=booking.expires_at,
        confirmed_at=booking.confirmed_at,
        cancelled_at=booking.cancelled_at,
        created_at=booking.created_at,
        updated_at=booking.updated_at,
        event_title=booking.event.title if booking.event else None,
        event_start_datetime=booking.event.start_datetime if booking.event else None,
        venue_name=booking.event.venue.name if (booking.event and booking.event.venue) else None,
        items=items_out,
    )
