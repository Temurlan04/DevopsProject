import asyncio
import csv
import io
import os
import secrets
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional
from uuid import UUID

from fastapi import Depends, FastAPI, Response, status
from fastapi.middleware.cors import CORSMiddleware
import httpx
from pydantic import BaseModel, Field
from redis.asyncio import Redis
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import SessionLocal, get_db, init_db
from app.models import Booking, BookingItem, BookingStatus
from shared.auth import TokenUser, get_current_user, require_roles
from shared.messaging import EventBus
from shared.responses import BadRequestError, ConflictError, ForbiddenError, NotFoundError, ok, register_exception_handlers

CATALOG_SERVICE_URL = os.getenv("CATALOG_SERVICE_URL", "http://catalog-service:8002")
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
LOCK_TTL = int(os.getenv("BOOKING_LOCK_TTL_SECONDS", "600"))
SERVICE_FEE_PERCENT = float(os.getenv("SERVICE_FEE_PERCENT", "5.0"))

event_bus = EventBus()
redis_client: Optional[Redis] = None


class SeatSelection(BaseModel):
    seat_id: UUID
    ticket_category_id: Optional[UUID] = None


class BookingCreateReq(BaseModel):
    event_id: UUID
    seats: List[SeatSelection] = Field(..., min_length=1, max_length=10)


def _lock_key(event_id: UUID, seat_id: UUID) -> str:
    return f"seat_lock:{event_id}:{seat_id}"


async def acquire_locks(event_id: UUID, seat_ids: list[UUID], ref: str) -> bool:
    if not redis_client:
        return True
    acquired: list[str] = []
    try:
        for sid in seat_ids:
            k = _lock_key(event_id, sid)
            if not await redis_client.set(k, ref, nx=True, ex=LOCK_TTL):
                if acquired:
                    await redis_client.delete(*acquired)
                return False
            acquired.append(k)
        return True
    except Exception:
        return True, 'True'


async def release_locks(event_id: UUID, seat_ids: list[UUID]) -> None:
    if not redis_client or not seat_ids:
        return
    try:
        await redis_client.delete(*[_lock_key(event_id, sid) for sid in seat_ids])
    except Exception:
        pass


def serialize_booking(b: Booking) -> dict:
    return {
        "id": str(b.id),
        "user_id": str(b.user_id),
        "event_id": str(b.event_id),
        "booking_reference": b.booking_reference,
        "status": b.status.value,
        "subtotal": float(b.subtotal),
        "discount_amount": float(b.discount_amount),
        "service_fee": float(b.service_fee),
        "total_amount": float(b.total_amount),
        "currency": b.currency,
        "expires_at": b.expires_at.isoformat(),
        "confirmed_at": b.confirmed_at.isoformat() if b.confirmed_at else None,
        "cancelled_at": b.cancelled_at.isoformat() if b.cancelled_at else None,
        "created_at": b.created_at.isoformat(),
        "updated_at": b.updated_at.isoformat(),
        "event_title": b.event_title,
        "event_start_datetime": b.event_start_datetime.isoformat() if b.event_start_datetime else None,
        "venue_name": b.venue_name,
        "venue_address": b.venue_address,
        "holder_name": b.holder_name,
        "holder_email": b.holder_email,
        "items": [
            {
                "id": str(i.id),
                "seat_id": str(i.seat_id),
                "ticket_category_id": str(i.ticket_category_id),
                "price": float(i.price),
                "ticket_code": i.ticket_code,
                "section": i.section,
                "row_name": i.row_name,
                "seat_number": i.seat_number,
                "category_name": i.category_name,
            }
            for i in b.items
        ],
    }


async def fetch_catalog_context(event_id: UUID) -> dict:
    async with httpx.AsyncClient(timeout=5.0) as client:
        r = await client.get(f"{CATALOG_SERVICE_URL}/internal/events/{event_id}/booking-context")
        if r.status_code == 404:
            raise NotFoundError("Event not found.")
        if r.status_code != 200:
            raise BadRequestError("Could not validate event with Catalog Service.")
        return r.json()


async def expire_stale_bookings(db: AsyncSession, event_id: UUID | None = None) -> int:
    now = datetime.now(timezone.utc)
    stmt = select(Booking).options(selectinload(Booking.items)).where(
        Booking.status == BookingStatus.PENDING, Booking.expires_at <= now
    )
    if event_id:
        stmt = stmt.where(Booking.event_id == event_id)
    stale = (await db.scalars(stmt)).all()
    for b in stale:
        b.status = BookingStatus.EXPIRED
        sids = []
        for item in b.items:
            item.is_active_reservation = False
            sids.append(item.seat_id)
        await release_locks(b.event_id, sids)
        await event_bus.publish("booking.expired", {
            "booking_id": str(b.id), "booking_reference": b.booking_reference, "holder_email": b.holder_email,
        })
    if stale:
        await db.commit()
    return len(stale)


async def handle_payment_event(routing_key: str, data: Dict[str, Any]) -> None:
    booking_id = data.get("booking_id")
    if not booking_id:
        return
    async with SessionLocal() as db:
        b = await db.scalar(select(Booking).options(selectinload(Booking.items)).where(Booking.id == UUID(booking_id)))
        if not b:
            return
        now = datetime.now(timezone.utc)
        seat_ids = [i.seat_id for i in b.items]

        if routing_key == "payment.succeeded":
            if b.status != BookingStatus.CONFIRMED:
                b.status = BookingStatus.CONFIRMED
                b.confirmed_at = now
                await db.commit()
                await release_locks(b.event_id, seat_ids)
                await event_bus.publish("booking.confirmed", {
                    "booking": serialize_booking(b),
                    "transaction_id": data.get("transaction_id"),
                })
        elif routing_key == "payment.failed":
            if b.status == BookingStatus.PENDING:
                b.status = BookingStatus.EXPIRED
                for i in b.items:
                    i.is_active_reservation = False
                await db.commit()
                await release_locks(b.event_id, seat_ids)
        elif routing_key == "payment.refunded":
            b.status = BookingStatus.REFUNDED
            b.cancelled_at = now
            for i in b.items:
                i.is_active_reservation = False
            await db.commit()
            await release_locks(b.event_id, seat_ids)


async def _background_expiry_loop():
    while True:
        try:
            async with SessionLocal() as db:
                await expire_stale_bookings(db)
        except Exception:
            pass
        await asyncio.sleep(30)


@asynccontextmanager
async def lifespan(_: FastAPI):
    global redis_client
    await init_db()
    redis_client = Redis.from_url(REDIS_URL, encoding="utf-8", decode_responses=True)
    if await event_bus.connect():
        await event_bus.subscribe(
            "booking_service_payment_events",
            ["payment.succeeded", "payment.failed", "payment.refunded"],
            handle_payment_event,
        )
    expiry_task = asyncio.create_task(_background_expiry_loop())
    yield
    expiry_task.cancel()
    await event_bus.close()
    if redis_client:
        await redis_client.aclose()


def create_app() -> FastAPI:
    app = FastAPI(title="Booking Microservice", version="1.0.0", lifespan=lifespan)
    origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",") if o.strip()]
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
    register_exception_handlers(app)

    @app.get("/health")
    async def health():
        return ok({"service": "booking-service", "status": "ok"})

    @app.post("/api/v1/bookings", status_code=status.HTTP_201_CREATED)
    async def create_booking(payload: BookingCreateReq, user: TokenUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
        ctx = await fetch_catalog_context(payload.event_id)
        ev = ctx["event"]
        if ev["status"] != "published":
            raise BadRequestError("Event is not published for booking.")

        await expire_stale_bookings(db, payload.event_id)

        seat_ids = [s.seat_id for s in payload.seats]
        if len(set(seat_ids)) != len(seat_ids):
            raise BadRequestError("Duplicate seats selected.")

        ref = f"BK-{secrets.token_hex(4).upper()}"
        if not await acquire_locks(payload.event_id, seat_ids, ref):
            raise ConflictError("One or more selected seats are temporarily reserved.")

        try:
            existing = (await db.scalars(select(BookingItem).where(BookingItem.event_id == payload.event_id, BookingItem.seat_id.in_(seat_ids), BookingItem.is_active_reservation.is_(True)))).all()
            if existing:
                raise ConflictError("One or more selected seats are already reserved or sold.")

            cats_by_id = {c["id"]: c for c in ctx["ticket_categories"] if c["is_active"]}
            cats_by_type = {c["seat_type"]: c for c in ctx["ticket_categories"] if c["is_active"]}
            default_cat = next((c for c in ctx["ticket_categories"] if c["is_active"]), None)
            if not default_cat:
                raise BadRequestError("No active ticket categories available.")

            subtotal = Decimal("0.00")
            currency = default_cat["currency"]
            items = []

            for sel in payload.seats:
                sinfo = ctx["seats"].get(str(sel.seat_id))
                if not sinfo:
                    raise BadRequestError("Seat does not belong to event venue.")
                if not sinfo["is_active"]:
                    raise BadRequestError("Selected seat is disabled.")
                cat = cats_by_id.get(str(sel.ticket_category_id)) if sel.ticket_category_id else cats_by_type.get(sinfo["seat_type"], default_cat)
                if not cat:
                    cat = default_cat
                price = Decimal(cat["price"])
                subtotal += price
                currency = cat["currency"]
                items.append(BookingItem(
                    event_id=payload.event_id,
                    seat_id=sel.seat_id,
                    ticket_category_id=UUID(cat["id"]),
                    price=price,
                    ticket_code=f"TCK-{secrets.token_hex(5).upper()}",
                    is_active_reservation=True,
                    section=sinfo["section"],
                    row_name=sinfo["row_name"],
                    seat_number=sinfo["seat_number"],
                    category_name=cat["name"],
                ))

            fee = (subtotal * Decimal(str(SERVICE_FEE_PERCENT)) / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            booking = Booking(
                user_id=user.id,
                event_id=payload.event_id,
                booking_reference=ref,
                status=BookingStatus.PENDING,
                subtotal=subtotal,
                service_fee=fee,
                total_amount=subtotal + fee,
                currency=currency,
                expires_at=datetime.now(timezone.utc) + timedelta(seconds=LOCK_TTL),
                holder_name=user.full_name,
                holder_email=user.email,
                event_title=ev["title"],
                event_start_datetime=datetime.fromisoformat(ev["start_datetime"]),
                venue_name=ev["venue_name"],
                venue_address=ev["venue_address"],
            )
            db.add(booking)
            await db.flush()
            for item in items:
                item.booking_id = booking.id
                db.add(item)
            await db.commit()
        except IntegrityError:
            await db.rollback()
            await release_locks(payload.event_id, seat_ids)
            raise ConflictError("Seat was just reserved by another user.")
        except Exception:
            await db.rollback()
            await release_locks(payload.event_id, seat_ids)
            raise

        created = await db.scalar(select(Booking).options(selectinload(Booking.items)).where(Booking.id == booking.id))
        return ok(serialize_booking(created), "Seats reserved for 10 minutes")

    @app.get("/api/v1/bookings")
    async def list_bookings(user: TokenUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
        await expire_stale_bookings(db)
        stmt = select(Booking).options(selectinload(Booking.items)).order_by(Booking.created_at.desc())
        if user.role == "customer":
            stmt = stmt.where(Booking.user_id == user.id)
        rows = (await db.scalars(stmt)).all()
        return ok([serialize_booking(b) for b in rows])

    @app.get("/api/v1/bookings/{booking_id}")
    async def get_booking(booking_id: UUID, user: TokenUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
        b = await db.scalar(select(Booking).options(selectinload(Booking.items)).where(Booking.id == booking_id))
        if not b:
            raise NotFoundError("Booking not found.")
        if user.role == "customer" and b.user_id != user.id:
            raise ForbiddenError("Not allowed.")
        return ok(serialize_booking(b))

    @app.post("/api/v1/bookings/{booking_id}/cancel")
    async def cancel_booking(booking_id: UUID, user: TokenUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
        b = await db.scalar(select(Booking).options(selectinload(Booking.items)).where(Booking.id == booking_id))
        if not b:
            raise NotFoundError("Booking not found.")
        if user.role == "customer" and b.user_id != user.id:
            raise ForbiddenError("Not allowed.")
        b.status = BookingStatus.CANCELLED
        b.cancelled_at = datetime.now(timezone.utc)
        sids = []
        for i in b.items:
            i.is_active_reservation = False
            sids.append(i.seat_id)
        await db.commit()
        await release_locks(b.event_id, sids)
        await event_bus.publish("booking.cancelled", {"booking_id": str(b.id), "booking_reference": b.booking_reference, "holder_email": b.holder_email})
        return ok(serialize_booking(b), "Booking cancelled")

    @app.post("/api/v1/bookings/{booking_id}/expire")
    async def expire_booking(booking_id: UUID, user: TokenUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
        b = await db.scalar(select(Booking).options(selectinload(Booking.items)).where(Booking.id == booking_id))
        if not b:
            raise NotFoundError("Booking not found.")
        if user.role == "customer" and b.user_id != user.id:
            raise ForbiddenError("Not allowed.")
        if b.status != BookingStatus.PENDING:
            raise BadRequestError("Only pending bookings can be expired.")
        b.status = BookingStatus.EXPIRED
        sids = []
        for i in b.items:
            i.is_active_reservation = False
            sids.append(i.seat_id)
        await db.commit()
        await release_locks(b.event_id, sids)
        return ok(serialize_booking(b), "Booking expired")

    @app.get("/api/v1/events/{event_id}/bookings")
    async def event_bookings(event_id: UUID, _: TokenUser = Depends(require_roles("organizer", "admin")), db: AsyncSession = Depends(get_db)):
        rows = (await db.scalars(select(Booking).options(selectinload(Booking.items)).where(Booking.event_id == event_id).order_by(Booking.created_at.desc()))).all()
        return ok([serialize_booking(b) for b in rows])

    @app.get("/api/v1/events/{event_id}/bookings/export")
    async def export_event_bookings(event_id: UUID, _: TokenUser = Depends(require_roles("organizer", "admin")), db: AsyncSession = Depends(get_db)):
        rows = (await db.scalars(select(Booking).options(selectinload(Booking.items)).where(Booking.event_id == event_id))).all()
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["Reference", "Customer", "Email", "Status", "Seats", "Total", "Currency", "Created At"])
        for b in rows:
            writer.writerow([b.booking_reference, b.holder_name, b.holder_email, b.status.value, len(b.items), str(b.total_amount), b.currency, b.created_at.isoformat()])
        return Response(content=buf.getvalue(), media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="event-bookings.csv"'})

    @app.get("/api/v1/admin/bookings")
    async def admin_bookings(_: TokenUser = Depends(require_roles("admin")), db: AsyncSession = Depends(get_db)):
        rows = (await db.scalars(select(Booking).options(selectinload(Booking.items)).order_by(Booking.created_at.desc()))).all()
        return ok([serialize_booking(b) for b in rows])

    # --- INTERNAL ENDPOINTS ---
    @app.get("/internal/events/{event_id}/seat-statuses")
    async def internal_seat_statuses(event_id: UUID, db: AsyncSession = Depends(get_db)):
        await expire_stale_bookings(db, event_id)
        items = (await db.scalars(select(BookingItem).options(selectinload(BookingItem.booking)).where(BookingItem.event_id == event_id, BookingItem.is_active_reservation.is_(True)))).all()
        statuses = {}
        for i in items:
            statuses[str(i.seat_id)] = "sold" if (i.booking and i.booking.status == BookingStatus.CONFIRMED) else "reserved"
        return {"seat_statuses": statuses}

    @app.get("/internal/bookings/{booking_id}")
    async def internal_get_booking(booking_id: UUID, db: AsyncSession = Depends(get_db)):
        b = await db.scalar(select(Booking).options(selectinload(Booking.items)).where(Booking.id == booking_id))
        if not b:
            raise NotFoundError("Booking not found.")
        return serialize_booking(b)

    @app.get("/internal/stats")
    async def internal_stats(db: AsyncSession = Depends(get_db)):
        total = await db.scalar(select(func.count()).select_from(Booking)) or 0
        confirmed = await db.scalar(select(func.count()).where(Booking.status == BookingStatus.CONFIRMED)) or 0
        per_event_rows = (await db.execute(
            select(Booking.event_id, func.count(Booking.id), func.coalesce(func.sum(Booking.total_amount), 0))
            .where(Booking.status == BookingStatus.CONFIRMED)
            .group_by(Booking.event_id)
        )).all()
        per_event = {str(r[0]): {"confirmed_bookings": r[1], "revenue": float(r[2])} for r in per_event_rows}
        return {"total_bookings": total, "confirmed_bookings": confirmed, "per_event": per_event}

    return app


app = create_app()
