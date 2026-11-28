from contextlib import asynccontextmanager
from datetime import datetime, timezone
from decimal import Decimal
import os
from pathlib import Path
import re
import secrets
from typing import List, Optional, Union
from uuid import UUID, uuid4

from fastapi import Depends, FastAPI, File, Query, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import httpx
from pydantic import BaseModel, ConfigDict, Field
from redis.asyncio import Redis
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db, init_and_seed_db
from app.models import Event, EventStatus, Seat, SeatType, TicketCategory, Venue
from shared.auth import TokenUser, get_optional_user, require_roles
from shared.messaging import EventBus
from shared.responses import BadRequestError, ConflictError, ForbiddenError, NotFoundError, ok, register_exception_handlers

BOOKING_SERVICE_URL = os.getenv("BOOKING_SERVICE_URL", "http://booking-service:8003")
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", "/app/uploads"))

event_bus = EventBus()
redis_client: Optional[Redis] = None


def slugify(text: str, suffix: bool = False) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")[:240] or "event"
    return f"{s}-{secrets.token_hex(3)}" if suffix else s


class VenueCreate(BaseModel):
    name: str
    address: str
    city: str
    country: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    capacity: int = 0
    description: Optional[str] = None
    image_url: Optional[str] = None


class VenueUpdate(BaseModel):
    name: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    country: Optional[str] = None
    capacity: Optional[int] = None
    description: Optional[str] = None
    image_url: Optional[str] = None


class VenueOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    address: str
    city: str
    country: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    capacity: int
    description: Optional[str] = None
    image_url: Optional[str] = None


class SeatCreate(BaseModel):
    section: str
    row_name: str
    seat_number: str
    seat_type: SeatType = SeatType.STANDARD
    position_x: float = 0.0
    position_y: float = 0.0
    is_active: bool = True


class SeatBulkCreate(BaseModel):
    seats: List[SeatCreate]


class SeatUpdate(BaseModel):
    section: Optional[str] = None
    row_name: Optional[str] = None
    seat_number: Optional[str] = None
    seat_type: Optional[SeatType] = None
    is_active: Optional[bool] = None


class SeatOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    venue_id: UUID
    section: str
    row_name: str
    seat_number: str
    seat_type: SeatType
    position_x: float
    position_y: float
    is_active: bool


class TicketCategoryCreate(BaseModel):
    name: str
    description: Optional[str] = None
    seat_type: SeatType = SeatType.STANDARD
    price: Decimal = Field(..., ge=0)
    currency: str = "USD"
    quantity: int = Field(..., ge=0)
    sale_start: datetime
    sale_end: datetime
    is_active: bool = True


class TicketCategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    event_id: UUID
    name: str
    description: Optional[str] = None
    seat_type: SeatType
    price: Decimal
    currency: str
    quantity: int
    sale_start: datetime
    sale_end: datetime
    is_active: bool


class EventCreate(BaseModel):
    venue_id: UUID
    title: str
    description: str
    category: str
    image_url: Optional[str] = None
    start_datetime: datetime
    end_datetime: datetime
    age_limit: Optional[int] = None
    language: str = "English"
    terms_and_conditions: Optional[str] = None
    ticket_categories: Optional[List[TicketCategoryCreate]] = None


class EventUpdate(BaseModel):
    venue_id: Optional[UUID] = None
    title: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    image_url: Optional[str] = None
    start_datetime: Optional[datetime] = None
    end_datetime: Optional[datetime] = None
    age_limit: Optional[int] = None
    language: Optional[str] = None
    terms_and_conditions: Optional[str] = None


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    organizer_id: UUID
    venue_id: UUID
    title: str
    slug: str
    description: str
    category: str
    image_url: Optional[str] = None
    start_datetime: datetime
    end_datetime: datetime
    status: EventStatus
    age_limit: Optional[int] = None
    language: str
    terms_and_conditions: Optional[str] = None
    rejection_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    venue: Optional[VenueOut] = None
    ticket_categories: List[TicketCategoryOut] = []
    min_price: Optional[float] = None
    available_seats_count: Optional[int] = None


class RejectReq(BaseModel):
    reason: Optional[str] = "Rejected by administrator"


async def _fetch_taken_seat_statuses(event_id: UUID) -> dict[str, str]:
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            r = await client.get(f"{BOOKING_SERVICE_URL}/internal/events/{event_id}/seat-statuses")
            if r.status_code == 200:
                return r.json().get("seat_statuses", {})
    except Exception:
        pass
    return {}


async def _find_event(db: AsyncSession, id_or_slug: str) -> Event | None:
    stmt = select(Event).options(selectinload(Event.venue), selectinload(Event.ticket_categories)).where(Event.deleted_at.is_(None))
    try:
        stmt = stmt.where(Event.id == UUID(id_or_slug))
    except ValueError:
        stmt = stmt.where(Event.slug == id_or_slug)
    return await db.scalar(stmt)


async def _enrich_event(db: AsyncSession, ev: Event) -> dict:
    out = EventOut.model_validate(ev)
    prices = [float(c.price) for c in ev.ticket_categories if c.is_active]
    out.min_price = min(prices) if prices else None
    total_active = await db.scalar(select(func.count()).where(Seat.venue_id == ev.venue_id, Seat.is_active.is_(True))) or 0
    taken = await _fetch_taken_seat_statuses(ev.id)
    out.available_seats_count = max(0, total_active - len(taken))
    return out.model_dump(mode="json")


@asynccontextmanager
async def lifespan(_: FastAPI):
    global redis_client
    await init_and_seed_db()
    redis_client = Redis.from_url(REDIS_URL, encoding="utf-8", decode_responses=True)
    await event_bus.connect()
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    yield
    await event_bus.close()
    if redis_client:
        await redis_client.aclose()


def create_app() -> FastAPI:
    app = FastAPI(title="Catalog Microservice (Events, Venues & Seats)", version="1.0.0", lifespan=lifespan)
    origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",") if o.strip()]
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
    register_exception_handlers(app)

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    app.mount("/uploads", StaticFiles(directory=str(UPLOAD_DIR)), name="uploads")

    @app.get("/health")
    async def health():
        return ok({"service": "catalog-service", "status": "ok"})

    # --- VENUES ---
    @app.get("/api/v1/venues")
    async def list_venues(page: int = 1, page_size: int = 50, db: AsyncSession = Depends(get_db)):
        venues = (await db.scalars(select(Venue).where(Venue.deleted_at.is_(None)).order_by(Venue.name))).all()
        return ok({"items": [VenueOut.model_validate(v).model_dump(mode="json") for v in venues], "total": len(venues), "page": page, "page_size": page_size, "total_pages": 1})

    @app.post("/api/v1/venues", status_code=status.HTTP_201_CREATED)
    async def create_venue(payload: VenueCreate, _: TokenUser = Depends(require_roles("organizer", "admin")), db: AsyncSession = Depends(get_db)):
        v = Venue(**payload.model_dump())
        db.add(v)
        await db.commit()
        await db.refresh(v)
        return ok(VenueOut.model_validate(v).model_dump(mode="json"), "Venue created")

    @app.get("/api/v1/venues/{venue_id}")
    async def get_venue(venue_id: UUID, db: AsyncSession = Depends(get_db)):
        v = await db.scalar(select(Venue).where(Venue.id == venue_id, Venue.deleted_at.is_(None)))
        if not v:
            raise NotFoundError("Venue not found.")
        return ok(VenueOut.model_validate(v).model_dump(mode="json"))

    @app.patch("/api/v1/venues/{venue_id}")
    async def update_venue(venue_id: UUID, payload: VenueUpdate, _: TokenUser = Depends(require_roles("organizer", "admin")), db: AsyncSession = Depends(get_db)):
        v = await db.scalar(select(Venue).where(Venue.id == venue_id, Venue.deleted_at.is_(None)))
        if not v:
            raise NotFoundError("Venue not found.")
        for k, val in payload.model_dump(exclude_unset=True).items():
            setattr(v, k, val)
        await db.commit()
        await db.refresh(v)
        return ok(VenueOut.model_validate(v).model_dump(mode="json"), "Venue updated")

    @app.delete("/api/v1/venues/{venue_id}")
    async def delete_venue(venue_id: UUID, _: TokenUser = Depends(require_roles("organizer", "admin")), db: AsyncSession = Depends(get_db)):
        v = await db.scalar(select(Venue).where(Venue.id == venue_id, Venue.deleted_at.is_(None)))
        if not v:
            raise NotFoundError("Venue not found.")
        v.deleted_at = datetime.now(timezone.utc)
        await db.commit()
        return ok({"id": str(venue_id)}, "Venue deleted")

    # --- SEATS ---
    @app.get("/api/v1/venues/{venue_id}/seats")
    async def list_venue_seats(venue_id: UUID, db: AsyncSession = Depends(get_db)):
        seats = (await db.scalars(select(Seat).where(Seat.venue_id == venue_id).order_by(Seat.section, Seat.row_name, Seat.position_x))).all()
        return ok([SeatOut.model_validate(s).model_dump(mode="json") for s in seats])

    @app.post("/api/v1/venues/{venue_id}/seats", status_code=status.HTTP_201_CREATED)
    async def create_venue_seats(venue_id: UUID, payload: Union[SeatBulkCreate, SeatCreate], _: TokenUser = Depends(require_roles("organizer", "admin")), db: AsyncSession = Depends(get_db)):
        venue = await db.get(Venue, venue_id)
        if not venue:
            raise NotFoundError("Venue not found.")
        inputs = payload.seats if isinstance(payload, SeatBulkCreate) else [payload]
        created = []
        for item in inputs:
            dup = await db.scalar(select(Seat).where(Seat.venue_id == venue_id, Seat.section == item.section, Seat.row_name == item.row_name, Seat.seat_number == item.seat_number))
            if dup:
                raise ConflictError(f"Seat {item.row_name}-{item.seat_number} already exists.")
            s = Seat(venue_id=venue_id, **item.model_dump())
            db.add(s)
            created.append(s)
        await db.flush()
        venue.capacity = await db.scalar(select(func.count()).where(Seat.venue_id == venue_id)) or 0
        await db.commit()
        for s in created:
            await db.refresh(s)
        return ok([SeatOut.model_validate(s).model_dump(mode="json") for s in created], "Seats added")

    @app.patch("/api/v1/seats/{seat_id}")
    async def update_seat(seat_id: UUID, payload: SeatUpdate, _: TokenUser = Depends(require_roles("organizer", "admin")), db: AsyncSession = Depends(get_db)):
        s = await db.get(Seat, seat_id)
        if not s:
            raise NotFoundError("Seat not found.")
        for k, val in payload.model_dump(exclude_unset=True).items():
            setattr(s, k, val)
        await db.commit()
        await db.refresh(s)
        return ok(SeatOut.model_validate(s).model_dump(mode="json"), "Seat updated")

    @app.delete("/api/v1/seats/{seat_id}")
    async def delete_seat(seat_id: UUID, _: TokenUser = Depends(require_roles("organizer", "admin")), db: AsyncSession = Depends(get_db)):
        s = await db.get(Seat, seat_id)
        if not s:
            raise NotFoundError("Seat not found.")
        await db.delete(s)
        await db.commit()
        return ok({"id": str(seat_id)}, "Seat deleted")

    # --- EVENTS ---
    @app.get("/api/v1/events")
    async def list_events(
        search: str | None = None,
        category: str | None = None,
        city: str | None = None,
        organizer_only: bool = False,
        sort_by: str = Query("date"),
        page: int = Query(1, ge=1),
        page_size: int = Query(12, ge=1, le=100),
        user: TokenUser | None = Depends(get_optional_user),
        db: AsyncSession = Depends(get_db),
    ):
        stmt = select(Event).options(selectinload(Event.venue), selectinload(Event.ticket_categories)).where(Event.deleted_at.is_(None))
        if organizer_only and user and user.role in ("organizer", "admin"):
            if user.role == "organizer":
                stmt = stmt.where(Event.organizer_id == user.id)
        else:
            stmt = stmt.where(Event.status == EventStatus.PUBLISHED)
        if search:
            stmt = stmt.where(Event.title.ilike(f"%{search}%"))
        if category:
            stmt = stmt.where(Event.category.ilike(f"%{category}%"))
        if city:
            stmt = stmt.join(Venue).where(Venue.city.ilike(f"%{city}%"))

        events = (await db.scalars(stmt.order_by(Event.start_datetime.asc()))).all()
        enriched = [await _enrich_event(db, ev) for ev in events]
        if sort_by == "price":
            enriched.sort(key=lambda e: e["min_price"] if e["min_price"] is not None else 10**9)

        total = len(enriched)
        start = (page - 1) * page_size
        return ok({"items": enriched[start:start + page_size], "total": total, "page": page, "page_size": page_size, "total_pages": max(1, (total + page_size - 1) // page_size)})

    @app.post("/api/v1/events", status_code=status.HTTP_201_CREATED)
    async def create_event(payload: EventCreate, user: TokenUser = Depends(require_roles("organizer", "admin")), db: AsyncSession = Depends(get_db)):
        venue = await db.get(Venue, payload.venue_id)
        if not venue:
            raise NotFoundError("Venue not found.")
        base_slug = slugify(payload.title)
        slug = slugify(payload.title, suffix=True) if await db.scalar(select(Event).where(Event.slug == base_slug)) else base_slug
        ev = Event(
            organizer_id=user.id, venue_id=payload.venue_id, title=payload.title, slug=slug,
            description=payload.description, category=payload.category, image_url=payload.image_url,
            start_datetime=payload.start_datetime, end_datetime=payload.end_datetime,
            status=EventStatus.DRAFT, age_limit=payload.age_limit, language=payload.language,
            terms_and_conditions=payload.terms_and_conditions,
        )
        db.add(ev)
        await db.flush()
        for c in payload.ticket_categories or []:
            db.add(TicketCategory(event_id=ev.id, **c.model_dump()))
        await db.commit()
        await event_bus.publish("audit.event", {"actor_id": str(user.id), "action": "event.create", "resource_type": "event", "resource_id": str(ev.id), "details": {"title": ev.title}})
        refreshed = await _find_event(db, str(ev.id))
        return ok(await _enrich_event(db, refreshed), "Event created")

    @app.get("/api/v1/events/{event_id}")
    async def get_event(event_id: str, db: AsyncSession = Depends(get_db)):
        ev = await _find_event(db, event_id)
        if not ev:
            raise NotFoundError("Event not found.")
        return ok(await _enrich_event(db, ev))

    @app.patch("/api/v1/events/{event_id}")
    async def update_event(event_id: UUID, payload: EventUpdate, user: TokenUser = Depends(require_roles("organizer", "admin")), db: AsyncSession = Depends(get_db)):
        ev = await _find_event(db, str(event_id))
        if not ev:
            raise NotFoundError("Event not found.")
        if user.role == "organizer" and ev.organizer_id != user.id:
            raise ForbiddenError("Cannot edit another organizer's event.")
        for k, val in payload.model_dump(exclude_unset=True).items():
            setattr(ev, k, val)
        await db.commit()
        refreshed = await _find_event(db, str(event_id))
        return ok(await _enrich_event(db, refreshed), "Event updated")

    @app.delete("/api/v1/events/{event_id}")
    async def delete_event(event_id: UUID, user: TokenUser = Depends(require_roles("organizer", "admin")), db: AsyncSession = Depends(get_db)):
        ev = await _find_event(db, str(event_id))
        if not ev:
            raise NotFoundError("Event not found.")
        if user.role == "organizer" and ev.organizer_id != user.id:
            raise ForbiddenError("Not allowed.")
        ev.deleted_at = datetime.now(timezone.utc)
        await db.commit()
        return ok({"id": str(event_id)}, "Event deleted")

    @app.post("/api/v1/events/{event_id}/publish")
    async def publish_event(event_id: UUID, user: TokenUser = Depends(require_roles("organizer", "admin")), db: AsyncSession = Depends(get_db)):
        ev = await _find_event(db, str(event_id))
        if not ev:
            raise NotFoundError("Event not found.")
        if not ev.ticket_categories:
            raise BadRequestError("Add at least one ticket category first.")
        ev.status = EventStatus.PUBLISHED
        await db.commit()
        await event_bus.publish("audit.event", {"actor_id": str(user.id), "action": "event.publish", "resource_type": "event", "resource_id": str(ev.id)})
        return ok(await _enrich_event(db, await _find_event(db, str(event_id))), "Event published")

    @app.post("/api/v1/events/{event_id}/approve")
    async def approve_event(event_id: UUID, user: TokenUser = Depends(require_roles("admin")), db: AsyncSession = Depends(get_db)):
        ev = await _find_event(db, str(event_id))
        if not ev:
            raise NotFoundError("Event not found.")
        ev.status = EventStatus.PUBLISHED
        ev.rejection_reason = None
        await db.commit()
        await event_bus.publish("audit.event", {"actor_id": str(user.id), "action": "event.approve", "resource_type": "event", "resource_id": str(ev.id)})
        return ok(await _enrich_event(db, await _find_event(db, str(event_id))), "Event approved")

    @app.post("/api/v1/events/{event_id}/reject")
    async def reject_event(event_id: UUID, payload: RejectReq, user: TokenUser = Depends(require_roles("admin")), db: AsyncSession = Depends(get_db)):
        ev = await _find_event(db, str(event_id))
        if not ev:
            raise NotFoundError("Event not found.")
        ev.status = EventStatus.REJECTED
        ev.rejection_reason = payload.reason
        await db.commit()
        await event_bus.publish("audit.event", {"actor_id": str(user.id), "action": "event.reject", "resource_type": "event", "resource_id": str(ev.id)})
        return ok(await _enrich_event(db, await _find_event(db, str(event_id))), "Event rejected")

    @app.post("/api/v1/events/{event_id}/cancel")
    async def cancel_event(event_id: UUID, user: TokenUser = Depends(require_roles("organizer", "admin")), db: AsyncSession = Depends(get_db)):
        ev = await _find_event(db, str(event_id))
        if not ev:
            raise NotFoundError("Event not found.")
        ev.status = EventStatus.CANCELLED
        await db.commit()
        return ok(await _enrich_event(db, await _find_event(db, str(event_id))), "Event cancelled")

    @app.get("/api/v1/events/{event_id}/ticket-categories")
    async def event_categories(event_id: str, db: AsyncSession = Depends(get_db)):
        ev = await _find_event(db, event_id)
        if not ev:
            raise NotFoundError("Event not found.")
        return ok([TicketCategoryOut.model_validate(c).model_dump(mode="json") for c in ev.ticket_categories])

    @app.get("/api/v1/events/{event_id}/seats")
    async def get_event_seats(event_id: str, db: AsyncSession = Depends(get_db)):
        ev = await _find_event(db, event_id)
        if not ev:
            raise NotFoundError("Event not found.")
        seats = (await db.scalars(select(Seat).where(Seat.venue_id == ev.venue_id).order_by(Seat.position_y, Seat.position_x))).all()
        taken = await _fetch_taken_seat_statuses(ev.id)

        redis_locked: set[str] = set()
        if redis_client and seats:
            try:
                keys = [f"seat_lock:{ev.id}:{s.id}" for s in seats]
                vals = await redis_client.mget(keys)
                redis_locked = {str(s.id) for s, v in zip(seats, vals) if v is not None}
            except Exception:
                pass

        cats_by_type = {c.seat_type: c for c in ev.ticket_categories if c.is_active}
        default_cat = next((c for c in ev.ticket_categories if c.is_active), None)

        res = []
        for s in seats:
            sid = str(s.id)
            if not s.is_active:
                st = "disabled"
            elif sid in taken:
                st = taken[sid]
            elif sid in redis_locked:
                st = "reserved"
            else:
                st = "available"
            cat = cats_by_type.get(s.seat_type, default_cat)
            res.append({
                "id": sid, "venue_id": str(s.venue_id), "section": s.section, "row_name": s.row_name,
                "seat_number": s.seat_number, "seat_type": s.seat_type.value,
                "position_x": s.position_x, "position_y": s.position_y, "is_active": s.is_active,
                "status": st, "ticket_category_id": str(cat.id) if cat else None,
                "price": float(cat.price) if cat else 0.0, "currency": cat.currency if cat else "USD",
            })
        return ok(res)

    @app.get("/api/v1/admin/events")
    async def admin_events(_: TokenUser = Depends(require_roles("admin")), db: AsyncSession = Depends(get_db)):
        evs = (await db.scalars(select(Event).options(selectinload(Event.venue), selectinload(Event.ticket_categories)).where(Event.deleted_at.is_(None)).order_by(Event.created_at.desc()))).all()
        return ok([EventOut.model_validate(e).model_dump(mode="json") for e in evs])

    @app.post("/api/v1/uploads/image")
    async def upload_image(file: UploadFile = File(...), folder: str = Query("events"), _: TokenUser = Depends(require_roles("organizer", "admin"))):
        ext = ".png" if file.content_type == "image/png" else ".jpg"
        target_dir = UPLOAD_DIR / folder
        target_dir.mkdir(parents=True, exist_ok=True)
        fname = f"{uuid4().hex}{ext}"
        (target_dir / fname).write_bytes(await file.read())
        return ok({"url": f"/uploads/{folder}/{fname}"}, "Uploaded")

    # --- INTERNAL SERVICE-TO-SERVICE ENDPOINTS ---
    @app.get("/internal/events/{event_id}/booking-context")
    async def internal_booking_context(event_id: UUID, db: AsyncSession = Depends(get_db)):
        ev = await _find_event(db, str(event_id))
        if not ev:
            raise NotFoundError("Event not found.")
        seats = (await db.scalars(select(Seat).where(Seat.venue_id == ev.venue_id))).all()
        return {
            "event": {
                "id": str(ev.id), "title": ev.title, "slug": ev.slug, "status": ev.status.value,
                "start_datetime": ev.start_datetime.isoformat(),
                "venue_name": ev.venue.name if ev.venue else "",
                "venue_address": ev.venue.address if ev.venue else "",
            },
            "seats": {
                str(s.id): {
                    "id": str(s.id), "section": s.section, "row_name": s.row_name,
                    "seat_number": s.seat_number, "seat_type": s.seat_type.value, "is_active": s.is_active,
                }
                for s in seats
            },
            "ticket_categories": [
                {"id": str(c.id), "name": c.name, "seat_type": c.seat_type.value, "price": str(c.price), "currency": c.currency, "is_active": c.is_active}
                for c in ev.ticket_categories
            ],
        }

    @app.get("/internal/stats")
    async def internal_stats(db: AsyncSession = Depends(get_db)):
        events = (await db.scalars(select(Event).where(Event.deleted_at.is_(None)))).all()
        return {
            "total_events": len(events),
            "pending_events": sum(1 for e in events if e.status == EventStatus.PENDING_APPROVAL),
            "events_list": [{"event_id": str(e.id), "event_title": e.title, "category": e.category, "status": e.status.value} for e in events],
        }

    return app


app = create_app()
