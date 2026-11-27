import csv
import io
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_optional_user, require_roles
from app.core.exceptions import BadRequestError, ForbiddenError, NotFoundError
from app.db.session import get_db
from app.models.booking import Booking, BookingItem, BookingStatus
from app.models.event import Event, EventStatus
from app.models.seat import Seat
from app.models.ticket_category import TicketCategory
from app.models.user import User, UserRole
from app.models.venue import Venue
from app.schemas.common import ok
from app.schemas.event import EventCreate, EventOut, EventRejectRequest, EventUpdate, TicketCategoryCreate, TicketCategoryOut
from app.schemas.venue import EventSeatOut
from app.services.audit_service import log_audit
from app.services.booking_service import expire_stale_bookings_for_event, serialize_booking
from app.services.seat_lock_service import get_locked_seat_ids
from app.utils.slug import slugify

router = APIRouter(prefix="/events", tags=["Events"])


async def _find_event_by_id_or_slug(db: AsyncSession, event_id_or_slug: str) -> Event | None:
    stmt = (
        select(Event)
        .options(selectinload(Event.venue), selectinload(Event.ticket_categories))
        .where(Event.deleted_at.is_(None))
    )
    try:
        uid = UUID(event_id_or_slug)
        stmt = stmt.where(Event.id == uid)
    except ValueError:
        stmt = stmt.where(Event.slug == event_id_or_slug)
    return await db.scalar(stmt)


async def _enrich_event(db: AsyncSession, event: Event) -> dict:
    out = EventOut.model_validate(event)
    prices = [float(c.price) for c in event.ticket_categories if c.is_active]
    out.min_price = min(prices) if prices else None
    total_active_seats = await db.scalar(
        select(func.count()).where(Seat.venue_id == event.venue_id, Seat.is_active.is_(True))
    ) or 0
    taken_seats = await db.scalar(
        select(func.count()).where(BookingItem.event_id == event.id, BookingItem.is_active_reservation.is_(True))
    ) or 0
    out.available_seats_count = max(0, total_active_seats - taken_seats)
    return out.model_dump(mode="json")


@router.get("")
async def list_events(
    search: str | None = None,
    category: str | None = None,
    city: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    status_filter: EventStatus | None = Query(None, alias="status"),
    organizer_only: bool = False,
    sort_by: str = Query("date", pattern="^(date|price|popularity)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(12, ge=1, le=100),
    current_user: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Event).options(selectinload(Event.venue), selectinload(Event.ticket_categories)).where(Event.deleted_at.is_(None))

    if organizer_only and current_user and current_user.role in (UserRole.ORGANIZER, UserRole.ADMIN):
        if current_user.role == UserRole.ORGANIZER:
            stmt = stmt.where(Event.organizer_id == current_user.id)
        if status_filter:
            stmt = stmt.where(Event.status == status_filter)
    elif status_filter and current_user and current_user.role == UserRole.ADMIN:
        stmt = stmt.where(Event.status == status_filter)
    else:
        stmt = stmt.where(Event.status == EventStatus.PUBLISHED)

    if search:
        stmt = stmt.where(Event.title.ilike(f"%{search}%"))
    if category:
        stmt = stmt.where(Event.category.ilike(f"%{category}%"))
    if city:
        stmt = stmt.join(Venue).where(Venue.city.ilike(f"%{city}%"))
    if date_from:
        stmt = stmt.where(Event.start_datetime >= date_from)
    if date_to:
        stmt = stmt.where(Event.start_datetime <= date_to)

    events = (await db.scalars(stmt.order_by(Event.start_datetime.asc()))).all()

    enriched = [await _enrich_event(db, ev) for ev in events]

    if sort_by == "price":
        enriched.sort(key=lambda e: e["min_price"] if e["min_price"] is not None else 10**9)
    elif sort_by == "popularity":
        # Popularity approximated by bookings count
        booking_counts = {}
        for ev in events:
            cnt = await db.scalar(select(func.count()).where(Booking.event_id == ev.id)) or 0
            booking_counts[str(ev.id)] = cnt
        enriched.sort(key=lambda e: booking_counts.get(e["id"], 0), reverse=True)

    total = len(enriched)
    start = (page - 1) * page_size
    paginated_items = enriched[start : start + page_size]

    return ok(
        {
            "items": paginated_items,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": max(1, (total + page_size - 1) // page_size),
        }
    )


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_event(
    payload: EventCreate,
    current_user: User = Depends(require_roles(UserRole.ORGANIZER, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    venue = await db.scalar(select(Venue).where(Venue.id == payload.venue_id, Venue.deleted_at.is_(None)))
    if not venue:
        raise NotFoundError("Selected venue not found.")

    base_slug = slugify(payload.title)
    existing_slug = await db.scalar(select(Event).where(Event.slug == base_slug))
    final_slug = slugify(payload.title, add_suffix=True) if existing_slug else base_slug

    event = Event(
        organizer_id=current_user.id,
        venue_id=payload.venue_id,
        title=payload.title,
        slug=final_slug,
        description=payload.description,
        category=payload.category,
        image_url=payload.image_url,
        start_datetime=payload.start_datetime,
        end_datetime=payload.end_datetime,
        status=EventStatus.DRAFT,
        age_limit=payload.age_limit,
        language=payload.language,
        terms_and_conditions=payload.terms_and_conditions,
    )
    db.add(event)
    await db.flush()

    if payload.ticket_categories:
        for cat in payload.ticket_categories:
            db.add(TicketCategory(event_id=event.id, **cat.model_dump()))

    await log_audit(db, "event.create", "event", str(event.id), actor_id=current_user.id, details={"title": event.title})
    await db.commit()
    refreshed = await _find_event_by_id_or_slug(db, str(event.id))
    return ok(await _enrich_event(db, refreshed), "Event created successfully")


@router.get("/{event_id}")
async def get_event(event_id: str, db: AsyncSession = Depends(get_db)):
    event = await _find_event_by_id_or_slug(db, event_id)
    if not event:
        raise NotFoundError("Event not found.")
    return ok(await _enrich_event(db, event))


@router.patch("/{event_id}")
async def update_event(
    event_id: UUID,
    payload: EventUpdate,
    current_user: User = Depends(require_roles(UserRole.ORGANIZER, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    event = await _find_event_by_id_or_slug(db, str(event_id))
    if not event:
        raise NotFoundError("Event not found.")
    if current_user.role == UserRole.ORGANIZER and event.organizer_id != current_user.id:
        raise ForbiddenError("You can only edit your own events.")

    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(event, field, val)
    await db.commit()
    refreshed = await _find_event_by_id_or_slug(db, str(event.id))
    return ok(await _enrich_event(db, refreshed), "Event updated successfully")


@router.delete("/{event_id}")
async def delete_event(
    event_id: UUID,
    current_user: User = Depends(require_roles(UserRole.ORGANIZER, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    event = await _find_event_by_id_or_slug(db, str(event_id))
    if not event:
        raise NotFoundError("Event not found.")
    if current_user.role == UserRole.ORGANIZER and event.organizer_id != current_user.id:
        raise ForbiddenError("You can only delete your own events.")

    event.deleted_at = datetime.now(timezone.utc)
    await db.commit()
    return ok({"id": str(event_id)}, "Event deleted successfully")


@router.post("/{event_id}/publish")
async def publish_event(
    event_id: UUID,
    current_user: User = Depends(require_roles(UserRole.ORGANIZER, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    event = await _find_event_by_id_or_slug(db, str(event_id))
    if not event:
        raise NotFoundError("Event not found.")
    if current_user.role == UserRole.ORGANIZER and event.organizer_id != current_user.id:
        raise ForbiddenError("You can only publish your own events.")
    if not event.ticket_categories:
        raise BadRequestError("Add at least one ticket category before publishing.")

    # Admins publish directly; organizers publish (or submit for approval if desired — here we allow direct publish for smooth flow, while admin can also approve pending events)
    event.status = EventStatus.PUBLISHED
    event.rejection_reason = None
    await log_audit(db, "event.publish", "event", str(event.id), actor_id=current_user.id)
    await db.commit()
    refreshed = await _find_event_by_id_or_slug(db, str(event.id))
    return ok(await _enrich_event(db, refreshed), "Event published successfully")


@router.post("/{event_id}/approve")
async def approve_event(
    event_id: UUID,
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    event = await _find_event_by_id_or_slug(db, str(event_id))
    if not event:
        raise NotFoundError("Event not found.")
    event.status = EventStatus.PUBLISHED
    event.rejection_reason = None
    await log_audit(db, "event.approve", "event", str(event.id), actor_id=current_user.id)
    await db.commit()
    refreshed = await _find_event_by_id_or_slug(db, str(event.id))
    return ok(await _enrich_event(db, refreshed), "Event approved and published")


@router.post("/{event_id}/reject")
async def reject_event(
    event_id: UUID,
    payload: EventRejectRequest,
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    event = await _find_event_by_id_or_slug(db, str(event_id))
    if not event:
        raise NotFoundError("Event not found.")
    event.status = EventStatus.REJECTED
    event.rejection_reason = payload.reason
    await log_audit(db, "event.reject", "event", str(event.id), actor_id=current_user.id, details={"reason": payload.reason})
    await db.commit()
    refreshed = await _find_event_by_id_or_slug(db, str(event.id))
    return ok(await _enrich_event(db, refreshed), "Event rejected")


@router.post("/{event_id}/cancel")
async def cancel_event(
    event_id: UUID,
    current_user: User = Depends(require_roles(UserRole.ORGANIZER, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    event = await _find_event_by_id_or_slug(db, str(event_id))
    if not event:
        raise NotFoundError("Event not found.")
    if current_user.role == UserRole.ORGANIZER and event.organizer_id != current_user.id:
        raise ForbiddenError("You can only cancel your own events.")

    event.status = EventStatus.CANCELLED
    await log_audit(db, "event.cancel", "event", str(event.id), actor_id=current_user.id)
    await db.commit()
    refreshed = await _find_event_by_id_or_slug(db, str(event.id))
    return ok(await _enrich_event(db, refreshed), "Event cancelled successfully")


@router.get("/{event_id}/ticket-categories")
async def get_event_ticket_categories(event_id: str, db: AsyncSession = Depends(get_db)):
    event = await _find_event_by_id_or_slug(db, event_id)
    if not event:
        raise NotFoundError("Event not found.")
    return ok([TicketCategoryOut.model_validate(c).model_dump(mode="json") for c in event.ticket_categories])


@router.post("/{event_id}/ticket-categories", status_code=status.HTTP_201_CREATED)
async def add_event_ticket_category(
    event_id: UUID,
    payload: TicketCategoryCreate,
    current_user: User = Depends(require_roles(UserRole.ORGANIZER, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    event = await _find_event_by_id_or_slug(db, str(event_id))
    if not event:
        raise NotFoundError("Event not found.")
    if current_user.role == UserRole.ORGANIZER and event.organizer_id != current_user.id:
        raise ForbiddenError("Not authorized to edit this event.")

    cat = TicketCategory(event_id=event.id, **payload.model_dump())
    db.add(cat)
    await db.commit()
    await db.refresh(cat)
    return ok(TicketCategoryOut.model_validate(cat).model_dump(mode="json"), "Ticket category created")


@router.get("/{event_id}/seats")
async def get_event_seats(event_id: str, db: AsyncSession = Depends(get_db)):
    event = await _find_event_by_id_or_slug(db, event_id)
    if not event:
        raise NotFoundError("Event not found.")

    await expire_stale_bookings_for_event(db, event.id)
    await db.commit()

    seats = (
        await db.scalars(
            select(Seat).where(Seat.venue_id == event.venue_id).order_by(Seat.position_y, Seat.position_x, Seat.row_name, Seat.seat_number)
        )
    ).all()

    active_items = (
        await db.scalars(
            select(BookingItem)
            .options(selectinload(BookingItem.booking))
            .where(BookingItem.event_id == event.id, BookingItem.is_active_reservation.is_(True))
        )
    ).all()

    seat_status_map: dict[UUID, str] = {}
    for item in active_items:
        if item.booking and item.booking.status == BookingStatus.CONFIRMED:
            seat_status_map[item.seat_id] = "sold"
        else:
            seat_status_map[item.seat_id] = "reserved"

    redis_locked = await get_locked_seat_ids(event.id, [s.id for s in seats])

    categories_by_type = {c.seat_type: c for c in event.ticket_categories if c.is_active}
    default_cat = next((c for c in event.ticket_categories if c.is_active), None)

    result = []
    for s in seats:
        if not s.is_active:
            st = "disabled"
        elif s.id in seat_status_map:
            st = seat_status_map[s.id]
        elif s.id in redis_locked:
            st = "reserved"
        else:
            st = "available"

        cat = categories_by_type.get(s.seat_type, default_cat)
        result.append(
            EventSeatOut(
                id=s.id,
                venue_id=s.venue_id,
                section=s.section,
                row_name=s.row_name,
                seat_number=s.seat_number,
                seat_type=s.seat_type,
                position_x=s.position_x,
                position_y=s.position_y,
                is_active=s.is_active,
                status=st,
                ticket_category_id=cat.id if cat else None,
                price=float(cat.price) if cat else 0.0,
                currency=cat.currency if cat else "USD",
            ).model_dump(mode="json")
        )
    return ok(result)


@router.get("/{event_id}/bookings")
async def get_event_bookings(
    event_id: UUID,
    current_user: User = Depends(require_roles(UserRole.ORGANIZER, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    event = await _find_event_by_id_or_slug(db, str(event_id))
    if not event:
        raise NotFoundError("Event not found.")
    if current_user.role == UserRole.ORGANIZER and event.organizer_id != current_user.id:
        raise ForbiddenError("Not authorized to view bookings for this event.")

    bookings = (
        await db.scalars(
            select(Booking)
            .options(
                selectinload(Booking.items).selectinload(BookingItem.seat),
                selectinload(Booking.items).selectinload(BookingItem.ticket_category),
                selectinload(Booking.event).selectinload(Event.venue),
            )
            .where(Booking.event_id == event_id)
            .order_by(Booking.created_at.desc())
        )
    ).all()
    return ok([serialize_booking(b).model_dump(mode="json") for b in bookings])


@router.get("/{event_id}/bookings/export")
async def export_event_bookings_csv(
    event_id: UUID,
    current_user: User = Depends(require_roles(UserRole.ORGANIZER, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    event = await _find_event_by_id_or_slug(db, str(event_id))
    if not event:
        raise NotFoundError("Event not found.")
    if current_user.role == UserRole.ORGANIZER and event.organizer_id != current_user.id:
        raise ForbiddenError("Not authorized.")

    bookings = (
        await db.scalars(
            select(Booking)
            .options(selectinload(Booking.user), selectinload(Booking.items))
            .where(Booking.event_id == event_id)
            .order_by(Booking.created_at.desc())
        )
    ).all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Booking Reference", "Customer", "Email", "Status", "Seats", "Total", "Currency", "Created At"])
    for b in bookings:
        writer.writerow([
            b.booking_reference,
            b.user.full_name if b.user else "",
            b.user.email if b.user else "",
            b.status.value,
            len(b.items),
            str(b.total_amount),
            b.currency,
            b.created_at.isoformat(),
        ])

    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="bookings-{event.slug}.csv"'},
    )
