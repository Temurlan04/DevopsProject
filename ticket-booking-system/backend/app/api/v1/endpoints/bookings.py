from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user, require_roles
from app.core.exceptions import ForbiddenError
from app.db.session import get_db
from app.models.booking import Booking, BookingItem
from app.models.event import Event
from app.models.user import User, UserRole
from app.schemas.booking import BookingCreate
from app.schemas.common import ok
from app.services import booking_service

router = APIRouter(prefix="/bookings", tags=["Bookings"])


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_booking(
    payload: BookingCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    booking = await booking_service.create_booking(db, current_user, payload)
    return ok(booking_service.serialize_booking(booking).model_dump(mode="json"), "Seats reserved for 10 minutes")


@router.get("")
async def list_my_bookings(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await booking_service.expire_stale_bookings_for_event(db)
    await db.commit()

    stmt = (
        select(Booking)
        .options(
            selectinload(Booking.items).selectinload(BookingItem.seat),
            selectinload(Booking.items).selectinload(BookingItem.ticket_category),
            selectinload(Booking.event).selectinload(Event.venue),
        )
        .order_by(Booking.created_at.desc())
    )
    if current_user.role == UserRole.CUSTOMER:
        stmt = stmt.where(Booking.user_id == current_user.id)

    bookings = (await db.scalars(stmt)).all()
    return ok([booking_service.serialize_booking(b).model_dump(mode="json") for b in bookings])


@router.get("/{booking_id}")
async def get_booking(
    booking_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    booking = await booking_service.get_booking_with_relations(db, booking_id)
    if current_user.role == UserRole.CUSTOMER and booking.user_id != current_user.id:
        raise ForbiddenError("You can only view your own bookings.")
    return ok(booking_service.serialize_booking(booking).model_dump(mode="json"))


@router.post("/{booking_id}/cancel")
async def cancel_booking(
    booking_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    booking = await booking_service.cancel_booking(db, booking_id, current_user)
    return ok(booking_service.serialize_booking(booking).model_dump(mode="json"), "Booking cancelled successfully")


@router.post("/{booking_id}/expire")
async def expire_booking(
    booking_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    existing = await booking_service.get_booking_with_relations(db, booking_id)
    if current_user.role == UserRole.CUSTOMER and existing.user_id != current_user.id:
        raise ForbiddenError("Not allowed.")
    booking = await booking_service.expire_booking(db, booking_id)
    return ok(booking_service.serialize_booking(booking).model_dump(mode="json"), "Booking expired and seats released")
