from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import require_roles
from app.core.exceptions import NotFoundError
from app.db.session import get_db
from app.models.audit_log import AuditLog
from app.models.booking import Booking, BookingItem, BookingStatus
from app.models.event import Event, EventStatus
from app.models.payment import Payment, PaymentStatus
from app.models.ticket import Ticket
from app.models.user import User, UserRole
from app.schemas.admin import AuditLogOut, UserStatusUpdate
from app.schemas.auth import UserOut
from app.schemas.common import ok
from app.schemas.event import EventOut
from app.schemas.payment import PaymentOut
from app.services.audit_service import log_audit
from app.services.booking_service import serialize_booking

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.get("/dashboard")
async def admin_dashboard(
    _: User = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    total_users = await db.scalar(select(func.count()).where(User.deleted_at.is_(None))) or 0
    total_organizers = await db.scalar(select(func.count()).where(User.role == UserRole.ORGANIZER, User.deleted_at.is_(None))) or 0
    total_events = await db.scalar(select(func.count()).where(Event.deleted_at.is_(None))) or 0
    pending_events = await db.scalar(select(func.count()).where(Event.status == EventStatus.PENDING_APPROVAL, Event.deleted_at.is_(None))) or 0
    total_bookings = await db.scalar(select(func.count()).select_from(Booking)) or 0
    confirmed_bookings = await db.scalar(select(func.count()).where(Booking.status == BookingStatus.CONFIRMED)) or 0
    total_tickets = await db.scalar(select(func.count()).select_from(Ticket)) or 0
    total_revenue = await db.scalar(
        select(func.coalesce(func.sum(Payment.amount), Decimal("0.00"))).where(Payment.status == PaymentStatus.SUCCESSFUL)
    ) or Decimal("0.00")

    return ok(
        {
            "total_users": total_users,
            "total_organizers": total_organizers,
            "total_events": total_events,
            "pending_events": pending_events,
            "total_bookings": total_bookings,
            "confirmed_bookings": confirmed_bookings,
            "total_tickets": total_tickets,
            "total_revenue": float(total_revenue),
        }
    )


@router.get("/users")
async def list_users(
    role: UserRole | None = None,
    search: str | None = None,
    _: User = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(User).where(User.deleted_at.is_(None))
    if role:
        stmt = stmt.where(User.role == role)
    if search:
        stmt = stmt.where(User.email.ilike(f"%{search}%") | User.full_name.ilike(f"%{search}%"))
    users = (await db.scalars(stmt.order_by(User.created_at.desc()))).all()
    return ok([UserOut.model_validate(u).model_dump(mode="json") for u in users])


@router.patch("/users/{user_id}/status")
async def update_user_status(
    user_id: UUID,
    payload: UserStatusUpdate,
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    user = await db.get(User, user_id)
    if not user:
        raise NotFoundError("User not found.")
    if payload.is_active is not None:
        user.is_active = payload.is_active
    if payload.is_verified is not None:
        user.is_verified = payload.is_verified
    if payload.role is not None:
        user.role = payload.role

    await log_audit(db, "admin.user.status_update", "user", str(user.id), actor_id=admin_user.id, details=payload.model_dump(exclude_none=True, mode="json"))
    await db.commit()
    await db.refresh(user)
    return ok(UserOut.model_validate(user).model_dump(mode="json"), "User status updated")


@router.get("/events")
async def list_all_events(
    status_filter: EventStatus | None = Query(None, alias="status"),
    _: User = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Event).options(selectinload(Event.venue), selectinload(Event.ticket_categories)).where(Event.deleted_at.is_(None))
    if status_filter:
        stmt = stmt.where(Event.status == status_filter)
    events = (await db.scalars(stmt.order_by(Event.created_at.desc()))).all()
    return ok([EventOut.model_validate(e).model_dump(mode="json") for e in events])


@router.get("/bookings")
async def list_all_bookings(
    _: User = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    bookings = (
        await db.scalars(
            select(Booking)
            .options(
                selectinload(Booking.items).selectinload(BookingItem.seat),
                selectinload(Booking.items).selectinload(BookingItem.ticket_category),
                selectinload(Booking.event).selectinload(Event.venue),
            )
            .order_by(Booking.created_at.desc())
        )
    ).all()
    return ok([serialize_booking(b).model_dump(mode="json") for b in bookings])


@router.get("/payments")
async def list_all_payments(
    status_filter: PaymentStatus | None = Query(None, alias="status"),
    _: User = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Payment).order_by(Payment.created_at.desc())
    if status_filter:
        stmt = stmt.where(Payment.status == status_filter)
    payments = (await db.scalars(stmt)).all()
    return ok([PaymentOut.model_validate(p).model_dump(mode="json") for p in payments])


@router.get("/reports")
async def get_reports(
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ORGANIZER)),
    db: AsyncSession = Depends(get_db),
):
    events = (await db.scalars(select(Event).where(Event.deleted_at.is_(None)).order_by(Event.start_datetime.desc()))).all()
    report_rows = []
    for ev in events:
        bookings_count = await db.scalar(select(func.count()).where(Booking.event_id == ev.id, Booking.status == BookingStatus.CONFIRMED)) or 0
        revenue = await db.scalar(
            select(func.coalesce(func.sum(Booking.total_amount), Decimal("0.00"))).where(
                Booking.event_id == ev.id, Booking.status == BookingStatus.CONFIRMED
            )
        ) or Decimal("0.00")
        tickets_sold = await db.scalar(select(func.count()).where(Ticket.event_id == ev.id)) or 0
        report_rows.append(
            {
                "event_id": str(ev.id),
                "event_title": ev.title,
                "category": ev.category,
                "status": ev.status.value,
                "confirmed_bookings": bookings_count,
                "tickets_sold": tickets_sold,
                "revenue": float(revenue),
            }
        )
    return ok({"events": report_rows, "total_revenue": sum(r["revenue"] for r in report_rows)})


@router.get("/audit-logs")
async def list_audit_logs(
    limit: int = Query(100, ge=1, le=500),
    _: User = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    logs = (await db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit))).all()
    return ok([AuditLogOut.model_validate(l).model_dump(mode="json") for l in logs])
