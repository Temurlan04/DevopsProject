from uuid import UUID

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user, require_roles
from app.core.exceptions import ForbiddenError
from app.db.session import get_db
from app.models.booking import BookingItem
from app.models.event import Event
from app.models.ticket import Ticket
from app.models.user import User, UserRole
from app.schemas.common import ok
from app.schemas.ticket import TicketValidateRequest
from app.services import pdf_service, ticket_service

router = APIRouter(prefix="/tickets", tags=["Tickets"])


@router.get("")
async def list_tickets(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(Ticket)
        .options(
            selectinload(Ticket.event).selectinload(Event.venue),
            selectinload(Ticket.seat),
            selectinload(Ticket.booking),
            selectinload(Ticket.booking_item).selectinload(BookingItem.ticket_category),
            selectinload(Ticket.user),
        )
        .order_by(Ticket.issued_at.desc())
    )
    if current_user.role == UserRole.CUSTOMER:
        stmt = stmt.where(Ticket.user_id == current_user.id)

    tickets = (await db.scalars(stmt)).all()
    return ok([ticket_service.serialize_ticket(t, include_qr_image=True).model_dump(mode="json") for t in tickets])


@router.get("/{ticket_id}")
async def get_ticket(
    ticket_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ticket = await ticket_service.get_ticket_with_relations(db, ticket_id)
    if current_user.role == UserRole.CUSTOMER and ticket.user_id != current_user.id:
        raise ForbiddenError("You can only view your own tickets.")
    return ok(ticket_service.serialize_ticket(ticket, include_qr_image=True).model_dump(mode="json"))


@router.get("/{ticket_id}/download")
async def download_ticket_pdf(
    ticket_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ticket = await ticket_service.get_ticket_with_relations(db, ticket_id)
    if current_user.role == UserRole.CUSTOMER and ticket.user_id != current_user.id:
        raise ForbiddenError("You can only download your own tickets.")

    serialized = ticket_service.serialize_ticket(ticket, include_qr_image=False)
    pdf_bytes = pdf_service.generate_ticket_pdf(
        {
            "ticket_number": serialized.ticket_number,
            "qr_code": serialized.qr_code,
            "event_title": serialized.event_title,
            "event_datetime": serialized.event_start_datetime.strftime("%Y-%m-%d %H:%M UTC") if serialized.event_start_datetime else "",
            "venue_name": serialized.venue_name,
            "venue_address": serialized.venue_address,
            "section": serialized.section,
            "row_name": serialized.row_name,
            "seat_number": serialized.seat_number,
            "category_name": serialized.category_name,
            "price": f"{serialized.price:.2f}" if serialized.price is not None else "0.00",
            "currency": serialized.currency,
            "booking_reference": serialized.booking_reference,
            "holder_name": serialized.holder_name,
        }
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{serialized.ticket_number}.pdf"'},
    )


@router.post("/validate")
async def validate_ticket(
    payload: TicketValidateRequest,
    staff: User = Depends(require_roles(UserRole.ORGANIZER, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    result = await ticket_service.validate_ticket_code(
        db,
        code=payload.code,
        staff=staff,
        event_id=payload.event_id,
        mark_as_used=payload.mark_as_used,
    )
    return ok(result.model_dump(mode="json"), result.reason)


@router.post("/{ticket_id}/use")
async def use_ticket(
    ticket_id: UUID,
    staff: User = Depends(require_roles(UserRole.ORGANIZER, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    ticket = await ticket_service.mark_ticket_used(db, ticket_id, staff)
    return ok(ticket_service.serialize_ticket(ticket, include_qr_image=False).model_dump(mode="json"), "Ticket marked as used")
