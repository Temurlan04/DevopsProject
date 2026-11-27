import secrets
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.models.booking import Booking, BookingItem
from app.models.event import Event
from app.models.ticket import Ticket, TicketStatus
from app.models.user import User
from app.schemas.ticket import TicketOut, TicketValidateResponse
from app.services.qr_service import generate_qr_base64
from app.utils.tokens import create_ticket_qr_token, verify_ticket_qr_token


async def generate_tickets_for_booking(db: AsyncSession, booking: Booking) -> list[Ticket]:
    existing = (await db.scalars(select(Ticket).where(Ticket.booking_id == booking.id))).all()
    if existing:
        return list(existing)

    now = datetime.now(timezone.utc)
    created: list[Ticket] = []
    for item in booking.items:
        ticket_number = f"TKT-{secrets.token_hex(4).upper()}"
        qr_token = create_ticket_qr_token(ticket_number, str(booking.event_id))
        ticket = Ticket(
            booking_id=booking.id,
            booking_item_id=item.id,
            event_id=booking.event_id,
            user_id=booking.user_id,
            seat_id=item.seat_id,
            ticket_number=ticket_number,
            qr_code=qr_token,
            status=TicketStatus.VALID,
            issued_at=now,
        )
        db.add(ticket)
        created.append(ticket)

    await db.flush()
    return created


async def get_ticket_with_relations(db: AsyncSession, ticket_id: UUID) -> Ticket:
    ticket = await db.scalar(
        select(Ticket)
        .options(
            selectinload(Ticket.event).selectinload(Event.venue),
            selectinload(Ticket.seat),
            selectinload(Ticket.booking),
            selectinload(Ticket.booking_item).selectinload(BookingItem.ticket_category),
            selectinload(Ticket.user),
        )
        .where(Ticket.id == ticket_id)
    )
    if not ticket:
        raise NotFoundError("Ticket not found.")
    return ticket


def serialize_ticket(ticket: Ticket, include_qr_image: bool = True) -> TicketOut:
    return TicketOut(
        id=ticket.id,
        booking_id=ticket.booking_id,
        booking_item_id=ticket.booking_item_id,
        event_id=ticket.event_id,
        user_id=ticket.user_id,
        seat_id=ticket.seat_id,
        ticket_number=ticket.ticket_number,
        qr_code=ticket.qr_code,
        qr_image_base64=generate_qr_base64(ticket.qr_code) if include_qr_image else None,
        status=ticket.status,
        issued_at=ticket.issued_at,
        used_at=ticket.used_at,
        cancelled_at=ticket.cancelled_at,
        validated_by_id=ticket.validated_by_id,
        event_title=ticket.event.title if ticket.event else None,
        event_start_datetime=ticket.event.start_datetime if ticket.event else None,
        venue_name=ticket.event.venue.name if (ticket.event and ticket.event.venue) else None,
        venue_address=ticket.event.venue.address if (ticket.event and ticket.event.venue) else None,
        section=ticket.seat.section if ticket.seat else None,
        row_name=ticket.seat.row_name if ticket.seat else None,
        seat_number=ticket.seat.seat_number if ticket.seat else None,
        category_name=(
            ticket.booking_item.ticket_category.name
            if (ticket.booking_item and ticket.booking_item.ticket_category)
            else None
        ),
        price=float(ticket.booking_item.price) if ticket.booking_item else None,
        currency=ticket.booking.currency if ticket.booking else "USD",
        booking_reference=ticket.booking.booking_reference if ticket.booking else None,
        holder_name=ticket.user.full_name if ticket.user else None,
    )


async def validate_ticket_code(
    db: AsyncSession,
    code: str,
    staff: User,
    event_id: UUID | None = None,
    mark_as_used: bool = False,
) -> TicketValidateResponse:
    raw = code.strip()
    ticket_number = raw

    if raw.startswith("TBS."):
        decoded = verify_ticket_qr_token(raw)
        if not decoded:
            return TicketValidateResponse(valid=False, reason="Invalid or tampered QR verification token.", ticket=None)
        ticket_number = decoded.get("tn", "")

    stmt = (
        select(Ticket)
        .options(
            selectinload(Ticket.event).selectinload(Event.venue),
            selectinload(Ticket.seat),
            selectinload(Ticket.booking),
            selectinload(Ticket.booking_item).selectinload(BookingItem.ticket_category),
            selectinload(Ticket.user),
        )
        .where(Ticket.ticket_number == ticket_number)
    )
    if db.bind and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()

    ticket = await db.scalar(stmt)
    if not ticket:
        return TicketValidateResponse(valid=False, reason="Ticket does not exist.", ticket=None)

    if event_id and ticket.event_id != event_id:
        return TicketValidateResponse(
            valid=False,
            reason="Ticket belongs to a different event.",
            ticket=serialize_ticket(ticket, include_qr_image=False),
        )

    if ticket.status == TicketStatus.USED:
        return TicketValidateResponse(
            valid=False,
            reason=f"Ticket was already used at {ticket.used_at.isoformat() if ticket.used_at else 'earlier'}.",
            ticket=serialize_ticket(ticket, include_qr_image=False),
        )

    if ticket.status != TicketStatus.VALID:
        return TicketValidateResponse(
            valid=False,
            reason=f"Ticket is not valid (current status: {ticket.status.value}).",
            ticket=serialize_ticket(ticket, include_qr_image=False),
        )

    if mark_as_used:
        ticket.status = TicketStatus.USED
        ticket.used_at = datetime.now(timezone.utc)
        ticket.validated_by_id = staff.id
        await db.commit()
        await db.refresh(ticket)
        return TicketValidateResponse(
            valid=True,
            reason="Ticket validated and checked in successfully.",
            ticket=serialize_ticket(ticket, include_qr_image=False),
        )

    return TicketValidateResponse(
        valid=True,
        reason="Ticket is valid for entry.",
        ticket=serialize_ticket(ticket, include_qr_image=False),
    )


async def mark_ticket_used(db: AsyncSession, ticket_id: UUID, staff: User) -> Ticket:
    stmt = (
        select(Ticket)
        .options(
            selectinload(Ticket.event).selectinload(Event.venue),
            selectinload(Ticket.seat),
            selectinload(Ticket.booking),
            selectinload(Ticket.booking_item).selectinload(BookingItem.ticket_category),
            selectinload(Ticket.user),
        )
        .where(Ticket.id == ticket_id)
    )
    if db.bind and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()

    ticket = await db.scalar(stmt)
    if not ticket:
        raise NotFoundError("Ticket not found.")
    if ticket.status == TicketStatus.USED:
        raise ConflictError("Ticket has already been used.")
    if ticket.status != TicketStatus.VALID:
        raise BadRequestError(f"Ticket cannot be used (status: {ticket.status.value}).")

    ticket.status = TicketStatus.USED
    ticket.used_at = datetime.now(timezone.utc)
    ticket.validated_by_id = staff.id
    await db.commit()
    return await get_ticket_with_relations(db, ticket.id)
