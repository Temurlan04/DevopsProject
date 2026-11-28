from contextlib import asynccontextmanager
from datetime import datetime, timezone
import os
import secrets
from typing import Any, Dict, Optional
from uuid import UUID

from fastapi import Depends, FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import SessionLocal, get_db, init_db
from app.models import Ticket, TicketStatus
from app.qr_pdf import build_ticket_pdf, create_qr_token, generate_qr_base64, verify_qr_token
from shared.auth import TokenUser, get_current_user, require_roles
from shared.messaging import EventBus
from shared.responses import BadRequestError, ConflictError, ForbiddenError, NotFoundError, ok, register_exception_handlers

event_bus = EventBus()


class ValidateReq(BaseModel):
    code: str
    event_id: Optional[UUID] = None
    mark_as_used: bool = False


def serialize_ticket(t: Ticket, include_qr: bool = True) -> dict:
    return {
        "id": str(t.id),
        "booking_id": str(t.booking_id),
        "booking_item_id": str(t.booking_item_id),
        "event_id": str(t.event_id),
        "user_id": str(t.user_id),
        "seat_id": str(t.seat_id),
        "ticket_number": t.ticket_number,
        "qr_code": t.qr_code,
        "qr_image_base64": generate_qr_base64(t.qr_code) if include_qr else None,
        "status": t.status.value,
        "issued_at": t.issued_at.isoformat(),
        "used_at": t.used_at.isoformat() if t.used_at else None,
        "cancelled_at": t.cancelled_at.isoformat() if t.cancelled_at else None,
        "validated_by_id": str(t.validated_by_id) if t.validated_by_id else None,
        "event_title": t.event_title,
        "event_start_datetime": t.event_start_datetime.isoformat() if t.event_start_datetime else None,
        "venue_name": t.venue_name,
        "venue_address": t.venue_address,
        "section": t.section,
        "row_name": t.row_name,
        "seat_number": t.seat_number,
        "category_name": t.category_name,
        "price": t.price,
        "currency": t.currency,
        "booking_reference": t.booking_reference,
        "holder_name": t.holder_name,
    }


async def issue_tickets_from_booking_payload(db: AsyncSession, booking: Dict[str, Any]) -> list[Ticket]:
    bk_id = UUID(booking["id"])
    existing = (await db.scalars(select(Ticket).where(Ticket.booking_id == bk_id))).all()
    if existing:
        return list(existing)

    now = datetime.now(timezone.utc)
    start_dt = datetime.fromisoformat(booking["event_start_datetime"]) if booking.get("event_start_datetime") else None
    created = []
    for item in booking.get("items", []):
        tn = f"TKT-{secrets.token_hex(4).upper()}"
        qr = create_qr_token(tn, booking["event_id"])
        t = Ticket(
            booking_id=bk_id,
            booking_item_id=UUID(item["id"]),
            event_id=UUID(booking["event_id"]),
            user_id=UUID(booking["user_id"]),
            seat_id=UUID(item["seat_id"]),
            ticket_number=tn,
            qr_code=qr,
            status=TicketStatus.VALID,
            issued_at=now,
            booking_reference=booking.get("booking_reference", ""),
            event_title=booking.get("event_title", ""),
            event_start_datetime=start_dt,
            venue_name=booking.get("venue_name", ""),
            venue_address=booking.get("venue_address", ""),
            section=item.get("section", ""),
            row_name=item.get("row_name", ""),
            seat_number=item.get("seat_number", ""),
            category_name=item.get("category_name", ""),
            price=float(item.get("price", 0)),
            currency=booking.get("currency", "USD"),
            holder_name=booking.get("holder_name", ""),
        )
        db.add(t)
        created.append(t)
    await db.commit()
    return created


async def handle_domain_event(routing_key: str, data: Dict[str, Any]) -> None:
    async with SessionLocal() as db:
        if routing_key == "booking.confirmed":
            booking = data.get("booking")
            if booking:
                tickets = await issue_tickets_from_booking_payload(db, booking)
                await event_bus.publish("tickets.issued", {
                    "booking_id": booking["id"],
                    "booking_reference": booking.get("booking_reference"),
                    "event_title": booking.get("event_title"),
                    "holder_email": booking.get("holder_email"),
                    "ticket_count": len(tickets),
                })
        elif routing_key in ("booking.cancelled", "payment.refunded"):
            bk_id = data.get("booking_id")
            if not bk_id:
                return
            tickets = (await db.scalars(select(Ticket).where(Ticket.booking_id == UUID(bk_id)))).all()
            now = datetime.now(timezone.utc)
            new_status = TicketStatus.REFUNDED if routing_key == "payment.refunded" else TicketStatus.CANCELLED
            for t in tickets:
                if t.status == TicketStatus.VALID:
                    t.status = new_status
                    t.cancelled_at = now
            await db.commit()


@asynccontextmanager
async def lifespan(_: FastAPI):
    await init_db()
    if await event_bus.connect():
        await event_bus.subscribe(
            "ticket_service_saga_events",
            ["booking.confirmed", "booking.cancelled", "payment.refunded"],
            handle_domain_event,
        )
    yield
    await event_bus.close()


def create_app() -> FastAPI:
    app = FastAPI(title="Ticket Microservice (QR, PDF & Validation)", version="1.0.0", lifespan=lifespan)
    origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",") if o.strip()]
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
    register_exception_handlers(app)

    @app.get("/health")
    async def health():
        return ok({"service": "ticket-service", "status": "ok"})

    @app.get("/api/v1/tickets")
    async def list_tickets(user: TokenUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
        stmt = select(Ticket).order_by(Ticket.issued_at.desc())
        if user.role == "customer":
            stmt = stmt.where(Ticket.user_id == user.id)
        rows = (await db.scalars(stmt)).all()
        return ok([serialize_ticket(t, include_qr=True) for t in rows])

    @app.get("/api/v1/tickets/{ticket_id}")
    async def get_ticket(ticket_id: UUID, user: TokenUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
        t = await db.get(Ticket, ticket_id)
        if not t:
            raise NotFoundError("Ticket not found.")
        if user.role == "customer" and t.user_id != user.id:
            raise ForbiddenError("Not allowed.")
        return ok(serialize_ticket(t, include_qr=True))

    @app.get("/api/v1/tickets/{ticket_id}/download")
    async def download_ticket(ticket_id: UUID, user: TokenUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
        t = await db.get(Ticket, ticket_id)
        if not t:
            raise NotFoundError("Ticket not found.")
        if user.role == "customer" and t.user_id != user.id:
            raise ForbiddenError("Not allowed.")
        pdf = build_ticket_pdf({
            "ticket_number": t.ticket_number,
            "qr_code": t.qr_code,
            "event_title": t.event_title,
            "event_datetime": t.event_start_datetime.strftime("%Y-%m-%d %H:%M UTC") if t.event_start_datetime else "",
            "venue_name": t.venue_name,
            "venue_address": t.venue_address,
            "section": t.section,
            "row_name": t.row_name,
            "seat_number": t.seat_number,
            "category_name": t.category_name,
            "price": f"{t.price:.2f}",
            "currency": t.currency,
            "booking_reference": t.booking_reference,
            "holder_name": t.holder_name,
        })
        return Response(content=pdf, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{t.ticket_number}.pdf"'})

    @app.post("/api/v1/tickets/validate")
    async def validate_ticket(payload: ValidateReq, staff: TokenUser = Depends(require_roles("organizer", "admin")), db: AsyncSession = Depends(get_db)):
        raw = payload.code.strip()
        tn = raw
        if raw.startswith("TBS."):
            decoded = verify_qr_token(raw)
            if not decoded:
                return ok({"valid": False, "reason": "Invalid or tampered QR token.", "ticket": None}, "Invalid QR")
            tn = decoded.get("tn", "")

        t = await db.scalar(select(Ticket).where(Ticket.ticket_number == tn))
        if not t:
            return ok({"valid": False, "reason": "Ticket not found.", "ticket": None}, "Not found")
        if payload.event_id and t.event_id != payload.event_id:
            return ok({"valid": False, "reason": "Ticket belongs to a different event.", "ticket": serialize_ticket(t, False)}, "Wrong event")
        if t.status == TicketStatus.USED:
            return ok({"valid": False, "reason": f"Ticket already used at {t.used_at.isoformat() if t.used_at else 'earlier'}.", "ticket": serialize_ticket(t, False)}, "Already used")
        if t.status != TicketStatus.VALID:
            return ok({"valid": False, "reason": f"Ticket status is '{t.status.value}'.", "ticket": serialize_ticket(t, False)}, "Not valid")

        if payload.mark_as_used:
            t.status = TicketStatus.USED
            t.used_at = datetime.now(timezone.utc)
            t.validated_by_id = staff.id
            await db.commit()
            await db.refresh(t)
            return ok({"valid": True, "reason": "Ticket validated and checked in.", "ticket": serialize_ticket(t, False)}, "Checked in")

        return ok({"valid": True, "reason": "Ticket is valid for entry.", "ticket": serialize_ticket(t, False)}, "Valid")

    @app.post("/api/v1/tickets/{ticket_id}/use")
    async def use_ticket(ticket_id: UUID, staff: TokenUser = Depends(require_roles("organizer", "admin")), db: AsyncSession = Depends(get_db)):
        t = await db.get(Ticket, ticket_id)
        if not t:
            raise NotFoundError("Ticket not found.")
        if t.status == TicketStatus.USED:
            raise ConflictError("Ticket already used.")
        if t.status != TicketStatus.VALID:
            raise BadRequestError("Ticket is not valid.")
        t.status = TicketStatus.USED
        t.used_at = datetime.now(timezone.utc)
        t.validated_by_id = staff.id
        await db.commit()
        return ok(serialize_ticket(t, False), "Ticket marked as used")

    @app.get("/internal/stats")
    async def internal_stats(db: AsyncSession = Depends(get_db)):
        total = await db.scalar(select(func.count()).select_from(Ticket)) or 0
        rows = (await db.execute(select(Ticket.event_id, func.count(Ticket.id)).group_by(Ticket.event_id))).all()
        return {"total_tickets": total, "per_event": {str(r[0]): r[1] for r in rows}}

    return app


app = create_app()
