from datetime import datetime, timezone
from typing import List, Union
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_roles
from app.core.exceptions import ConflictError, NotFoundError
from app.db.session import get_db
from app.models.seat import Seat
from app.models.user import User, UserRole
from app.models.venue import Venue
from app.schemas.common import ok
from app.schemas.venue import SeatBulkCreate, SeatCreate, SeatOut, SeatUpdate, VenueCreate, VenueOut, VenueUpdate

router = APIRouter(tags=["Venues & Seats"])


@router.get("/venues")
async def list_venues(
    city: str | None = None,
    search: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Venue).where(Venue.deleted_at.is_(None))
    if city:
        stmt = stmt.where(Venue.city.ilike(f"%{city}%"))
    if search:
        stmt = stmt.where(Venue.name.ilike(f"%{search}%"))

    total = await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    venues = (await db.scalars(stmt.order_by(Venue.name).offset((page - 1) * page_size).limit(page_size))).all()
    return ok(
        {
            "items": [VenueOut.model_validate(v).model_dump(mode="json") for v in venues],
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": max(1, (total + page_size - 1) // page_size),
        }
    )


@router.post("/venues", status_code=status.HTTP_201_CREATED)
async def create_venue(
    payload: VenueCreate,
    _: User = Depends(require_roles(UserRole.ORGANIZER, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    venue = Venue(**payload.model_dump())
    db.add(venue)
    await db.commit()
    await db.refresh(venue)
    return ok(VenueOut.model_validate(venue).model_dump(mode="json"), "Venue created successfully")


@router.get("/venues/{venue_id}")
async def get_venue(venue_id: UUID, db: AsyncSession = Depends(get_db)):
    venue = await db.scalar(select(Venue).where(Venue.id == venue_id, Venue.deleted_at.is_(None)))
    if not venue:
        raise NotFoundError("Venue not found.")
    return ok(VenueOut.model_validate(venue).model_dump(mode="json"))


@router.patch("/venues/{venue_id}")
async def update_venue(
    venue_id: UUID,
    payload: VenueUpdate,
    _: User = Depends(require_roles(UserRole.ORGANIZER, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    venue = await db.scalar(select(Venue).where(Venue.id == venue_id, Venue.deleted_at.is_(None)))
    if not venue:
        raise NotFoundError("Venue not found.")
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(venue, field, val)
    await db.commit()
    await db.refresh(venue)
    return ok(VenueOut.model_validate(venue).model_dump(mode="json"), "Venue updated successfully")


@router.delete("/venues/{venue_id}")
async def delete_venue(
    venue_id: UUID,
    _: User = Depends(require_roles(UserRole.ORGANIZER, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    venue = await db.scalar(select(Venue).where(Venue.id == venue_id, Venue.deleted_at.is_(None)))
    if not venue:
        raise NotFoundError("Venue not found.")
    venue.deleted_at = datetime.now(timezone.utc)
    await db.commit()
    return ok({"id": str(venue_id)}, "Venue deleted successfully")


@router.get("/venues/{venue_id}/seats")
async def list_venue_seats(venue_id: UUID, db: AsyncSession = Depends(get_db)):
    venue = await db.scalar(select(Venue).where(Venue.id == venue_id, Venue.deleted_at.is_(None)))
    if not venue:
        raise NotFoundError("Venue not found.")
    seats = (
        await db.scalars(
            select(Seat).where(Seat.venue_id == venue_id).order_by(Seat.section, Seat.row_name, Seat.position_x, Seat.seat_number)
        )
    ).all()
    return ok([SeatOut.model_validate(s).model_dump(mode="json") for s in seats])


@router.post("/venues/{venue_id}/seats", status_code=status.HTTP_201_CREATED)
async def create_venue_seats(
    venue_id: UUID,
    payload: Union[SeatBulkCreate, SeatCreate],
    _: User = Depends(require_roles(UserRole.ORGANIZER, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    venue = await db.scalar(select(Venue).where(Venue.id == venue_id, Venue.deleted_at.is_(None)))
    if not venue:
        raise NotFoundError("Venue not found.")

    seat_inputs: List[SeatCreate] = payload.seats if isinstance(payload, SeatBulkCreate) else [payload]
    created: list[Seat] = []
    for item in seat_inputs:
        dup = await db.scalar(
            select(Seat).where(
                Seat.venue_id == venue_id,
                Seat.section == item.section,
                Seat.row_name == item.row_name,
                Seat.seat_number == item.seat_number,
            )
        )
        if dup:
            raise ConflictError(f"Seat {item.section} {item.row_name}-{item.seat_number} already exists.")
        seat = Seat(venue_id=venue_id, **item.model_dump())
        db.add(seat)
        created.append(seat)

    await db.flush()
    total_seats = await db.scalar(select(func.count()).where(Seat.venue_id == venue_id)) or 0
    venue.capacity = total_seats
    await db.commit()
    for s in created:
        await db.refresh(s)
    return ok([SeatOut.model_validate(s).model_dump(mode="json") for s in created], f"Added {len(created)} seat(s)")


@router.patch("/seats/{seat_id}")
async def update_seat(
    seat_id: UUID,
    payload: SeatUpdate,
    _: User = Depends(require_roles(UserRole.ORGANIZER, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    seat = await db.get(Seat, seat_id)
    if not seat:
        raise NotFoundError("Seat not found.")
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(seat, field, val)
    await db.commit()
    await db.refresh(seat)
    return ok(SeatOut.model_validate(seat).model_dump(mode="json"), "Seat updated successfully")


@router.delete("/seats/{seat_id}")
async def delete_seat(
    seat_id: UUID,
    _: User = Depends(require_roles(UserRole.ORGANIZER, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    seat = await db.get(Seat, seat_id)
    if not seat:
        raise NotFoundError("Seat not found.")
    venue_id = seat.venue_id
    await db.delete(seat)
    await db.flush()
    venue = await db.get(Venue, venue_id)
    if venue:
        venue.capacity = await db.scalar(select(func.count()).where(Seat.venue_id == venue_id)) or 0
    await db.commit()
    return ok({"id": str(seat_id)}, "Seat deleted successfully")
