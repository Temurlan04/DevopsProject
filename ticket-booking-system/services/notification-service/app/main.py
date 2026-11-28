import asyncio
from contextlib import asynccontextmanager
import logging
import os
from typing import Any, Dict
from uuid import UUID

from fastapi import Depends, FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import SessionLocal, get_db, init_db
from app.models import AuditLog
from shared.auth import TokenUser, require_roles
from shared.messaging import EventBus
from shared.responses import ok, register_exception_handlers

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(name)s | %(message)s")
logger = logging.getLogger("notification-service")

AUTH_URL = os.getenv("AUTH_SERVICE_URL", "http://auth-service:8001")
CATALOG_URL = os.getenv("CATALOG_SERVICE_URL", "http://catalog-service:8002")
BOOKING_URL = os.getenv("BOOKING_SERVICE_URL", "http://booking-service:8003")
PAYMENT_URL = os.getenv("PAYMENT_SERVICE_URL", "http://payment-service:8004")
TICKET_URL = os.getenv("TICKET_SERVICE_URL", "http://ticket-service:8005")

event_bus = EventBus()


async def send_email_notification(to_email: str, subject: str, body: str) -> None:
    if not to_email:
        return
    # Plug in SMTP / SendGrid / Amazon SES here
    logger.info("[NOTIFICATION EMAIL] To: %s | Subject: %s | %s", to_email, subject, body)


async def handle_event(routing_key: str, data: Dict[str, Any]) -> None:
    if routing_key == "audit.event":
        async with SessionLocal() as db:
            actor_raw = data.get("actor_id")
            db.add(AuditLog(
                actor_id=UUID(actor_raw) if actor_raw else None,
                action=data.get("action", "unknown"),
                resource_type=data.get("resource_type", "system"),
                resource_id=data.get("resource_id"),
                details=data.get("details", {}),
                ip_address=data.get("ip_address"),
            ))
            await db.commit()
        return

    # Transactional email dispatch from domain events
    if routing_key == "user.registered":
        await send_email_notification(data.get("email", ""), "Welcome to Ticket Booking System", f"Hello {data.get('full_name')}! Verify your email.")
    elif routing_key == "user.password_reset_requested":
        await send_email_notification(data.get("email", ""), "Password Reset Request", f"Reset token: {data.get('reset_token')}")
    elif routing_key == "payment.succeeded":
        await send_email_notification(data.get("holder_email", ""), f"Payment Successful ({data.get('booking_reference')})", f"Paid {data.get('amount')} {data.get('currency')}")
    elif routing_key == "payment.failed":
        await send_email_notification(data.get("holder_email", ""), f"Payment Failed ({data.get('booking_reference')})", "Your payment failed and seats were released.")
    elif routing_key == "payment.refunded":
        await send_email_notification(data.get("holder_email", ""), f"Refund Processed ({data.get('booking_reference')})", f"Refunded {data.get('amount')} {data.get('currency')}")
    elif routing_key == "tickets.issued":
        await send_email_notification(data.get("holder_email", ""), f"Your Tickets Are Ready ({data.get('event_title')})", f"{data.get('ticket_count')} QR ticket(s) issued.")
    elif routing_key == "booking.cancelled":
        await send_email_notification(data.get("holder_email", ""), f"Booking Cancelled ({data.get('booking_reference')})", "Your booking was cancelled.")
    elif routing_key == "booking.expired":
        await send_email_notification(data.get("holder_email", ""), f"Booking Expired ({data.get('booking_reference')})", "Your 10-minute seat hold expired.")


async def _safe_get_json(client: httpx.AsyncClient, url: str) -> dict:
    try:
        r = await client.get(url)
        return r.json() if r.status_code == 200 else {}
    except Exception:
        return {}


@asynccontextmanager
async def lifespan(_: FastAPI):
    await init_db()
    if await event_bus.connect():
        await event_bus.subscribe(
            "notification_and_audit_queue",
            [
                "audit.event",
                "user.registered",
                "user.password_reset_requested",
                "booking.cancelled",
                "booking.expired",
                "payment.succeeded",
                "payment.failed",
                "payment.refunded",
                "tickets.issued",
            ],
            handle_event,
        )
    yield
    await event_bus.close()


def create_app() -> FastAPI:
    app = FastAPI(title="Notification, Audit & Admin Aggregator Service", version="1.0.0", lifespan=lifespan)
    origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",") if o.strip()]
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
    register_exception_handlers(app)

    @app.get("/health")
    async def health():
        return ok({"service": "notification-service", "status": "ok"})

    @app.get("/api/v1/admin/audit-logs")
    async def list_audit_logs(limit: int = Query(100, ge=1, le=500), _: TokenUser = Depends(require_roles("admin")), db: AsyncSession = Depends(get_db)):
        rows = (await db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit))).all()
        return ok([
            {
                "id": str(r.id), "actor_id": str(r.actor_id) if r.actor_id else None,
                "action": r.action, "resource_type": r.resource_type, "resource_id": r.resource_id,
                "details": r.details, "ip_address": r.ip_address, "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ])

    @app.get("/api/v1/admin/dashboard")
    async def admin_dashboard(_: TokenUser = Depends(require_roles("admin"))):
        async with httpx.AsyncClient(timeout=4.0) as client:
            auth_s, cat_s, bk_s, pay_s, tkt_s = await asyncio.gather(
                _safe_get_json(client, f"{AUTH_URL}/internal/stats"),
                _safe_get_json(client, f"{CATALOG_URL}/internal/stats"),
                _safe_get_json(client, f"{BOOKING_URL}/internal/stats"),
                _safe_get_json(client, f"{PAYMENT_URL}/internal/stats"),
                _safe_get_json(client, f"{TICKET_URL}/internal/stats"),
            )
        return ok({
            "total_users": auth_s.get("total_users", 0),
            "total_organizers": auth_s.get("total_organizers", 0),
            "total_events": cat_s.get("total_events", 0),
            "pending_events": cat_s.get("pending_events", 0),
            "total_bookings": bk_s.get("total_bookings", 0),
            "confirmed_bookings": bk_s.get("confirmed_bookings", 0),
            "total_tickets": tkt_s.get("total_tickets", 0),
            "total_revenue": pay_s.get("total_revenue", 0.0),
        })

    @app.get("/api/v1/admin/reports")
    async def admin_reports(_: TokenUser = Depends(require_roles("admin", "organizer"))):
        async with httpx.AsyncClient(timeout=4.0) as client:
            cat_s, bk_s, tkt_s = await asyncio.gather(
                _safe_get_json(client, f"{CATALOG_URL}/internal/stats"),
                _safe_get_json(client, f"{BOOKING_URL}/internal/stats"),
                _safe_get_json(client, f"{TICKET_URL}/internal/stats"),
            )
        bk_map = bk_s.get("per_event", {})
        tkt_map = tkt_s.get("per_event", {})
        rows = []
        for ev in cat_s.get("events_list", []):
            eid = ev["event_id"]
            rows.append({
                "event_id": eid,
                "event_title": ev["event_title"],
                "category": ev["category"],
                "status": ev["status"],
                "confirmed_bookings": bk_map.get(eid, {}).get("confirmed_bookings", 0),
                "tickets_sold": tkt_map.get(eid, 0),
                "revenue": bk_map.get(eid, {}).get("revenue", 0.0),
            })
        return ok({"events": rows, "total_revenue": sum(r["revenue"] for r in rows)})

    return app


app = create_app()
