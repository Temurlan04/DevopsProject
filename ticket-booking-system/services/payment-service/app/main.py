from contextlib import asynccontextmanager
from datetime import datetime, timezone
from decimal import Decimal
import os
from typing import Any, Dict, Optional
from uuid import UUID, uuid4

from fastapi import Depends, FastAPI, Header, Request, status
from fastapi.middleware.cors import CORSMiddleware
import httpx
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db, init_db
from app.models import Payment, PaymentStatus, PaymentWebhookEvent
from app.providers import get_provider
from shared.auth import TokenUser, get_current_user, require_roles
from shared.messaging import EventBus
from shared.responses import BadRequestError, ForbiddenError, NotFoundError, UnauthorizedError, ok, register_exception_handlers

BOOKING_SERVICE_URL = os.getenv("BOOKING_SERVICE_URL", "http://booking-service:8003")
event_bus = EventBus()


class PaymentCreateReq(BaseModel):
    booking_id: UUID
    provider: Optional[str] = None


class WebhookReq(BaseModel):
    event_id: str
    provider: str = "mock"
    transaction_id: str
    status: str
    amount: Optional[Decimal] = None


class MockCompleteReq(BaseModel):
    outcome: str = "successful"


class RefundReq(BaseModel):
    reason: Optional[str] = "Requested refund"


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    booking_id: UUID
    user_id: UUID
    provider: str
    transaction_id: str
    amount: Decimal
    currency: str
    status: PaymentStatus
    payment_url: Optional[str] = None
    paid_at: Optional[datetime] = None
    refunded_at: Optional[datetime] = None
    metadata_: Dict[str, Any] = {}
    created_at: datetime
    updated_at: datetime


async def fetch_booking(booking_id: UUID) -> dict:
    async with httpx.AsyncClient(timeout=5.0) as client:
        r = await client.get(f"{BOOKING_SERVICE_URL}/internal/bookings/{booking_id}")
        if r.status_code == 404:
            raise NotFoundError("Booking not found.")
        if r.status_code != 200:
            raise BadRequestError("Unable to verify booking with Booking Service.")
        return r.json()


async def _process_webhook_logic(db: AsyncSession, payload: WebhookReq) -> dict:
    existing = await db.scalar(select(PaymentWebhookEvent).where(
        PaymentWebhookEvent.provider == payload.provider,
        PaymentWebhookEvent.external_event_id == payload.event_id,
    ))
    if existing:
        return {"idempotent_replay": True, "transaction_id": payload.transaction_id}

    payment = await db.scalar(select(Payment).where(Payment.transaction_id == payload.transaction_id))
    if not payment:
        raise NotFoundError("Payment transaction not found.")

    now = datetime.now(timezone.utc)
    db.add(PaymentWebhookEvent(
        provider=payload.provider,
        external_event_id=payload.event_id,
        transaction_id=payload.transaction_id,
        event_type=payload.status,
        payload=payload.model_dump(mode="json"),
        processed_at=now,
    ))

    st = payload.status.lower()
    if st == "successful":
        payment.status = PaymentStatus.SUCCESSFUL
        payment.paid_at = now
        await db.commit()
        await event_bus.publish("payment.succeeded", {
            "payment_id": str(payment.id),
            "booking_id": str(payment.booking_id),
            "booking_reference": payment.booking_reference,
            "transaction_id": payment.transaction_id,
            "amount": str(payment.amount),
            "currency": payment.currency,
            "holder_email": payment.holder_email,
        })
    elif st in ("failed", "cancelled"):
        payment.status = PaymentStatus.FAILED if st == "failed" else PaymentStatus.CANCELLED
        await db.commit()
        await event_bus.publish("payment.failed", {
            "payment_id": str(payment.id),
            "booking_id": str(payment.booking_id),
            "booking_reference": payment.booking_reference,
            "transaction_id": payment.transaction_id,
            "holder_email": payment.holder_email,
        })
    else:
        await db.commit()

    return {"idempotent_replay": False, "transaction_id": payment.transaction_id, "status": payment.status.value}


@asynccontextmanager
async def lifespan(_: FastAPI):
    await init_db()
    await event_bus.connect()
    yield
    await event_bus.close()


def create_app() -> FastAPI:
    app = FastAPI(title="Payment Microservice", version="1.0.0", lifespan=lifespan)
    origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",") if o.strip()]
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
    register_exception_handlers(app)

    @app.get("/health")
    async def health():
        return ok({"service": "payment-service", "status": "ok"})

    @app.post("/api/v1/payments", status_code=status.HTTP_201_CREATED)
    async def create_payment(payload: PaymentCreateReq, user: TokenUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
        booking = await fetch_booking(payload.booking_id)
        if user.role == "customer" and booking["user_id"] != str(user.id):
            raise ForbiddenError("You can only pay for your own bookings.")
        if booking["status"] != "pending":
            raise BadRequestError(f"Booking status '{booking['status']}' cannot be paid.")

        provider = get_provider(payload.provider)
        amount = Decimal(str(booking["total_amount"]))
        init_res = await provider.create_payment(str(payload.booking_id), amount, booking["currency"])

        p = Payment(
            booking_id=payload.booking_id,
            user_id=user.id,
            booking_reference=booking["booking_reference"],
            holder_email=booking.get("holder_email") or user.email,
            provider=provider.name,
            transaction_id=init_res["transaction_id"],
            amount=amount,
            currency=booking["currency"],
            status=PaymentStatus.PENDING,
            payment_url=init_res["payment_url"],
            metadata_={"booking_reference": booking["booking_reference"]},
        )
        db.add(p)
        await db.commit()
        await db.refresh(p)
        return ok(PaymentOut.model_validate(p).model_dump(mode="json"), "Payment session created")

    @app.get("/api/v1/payments")
    async def list_payments(user: TokenUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
        stmt = select(Payment).order_by(Payment.created_at.desc())
        if user.role == "customer":
            stmt = stmt.where(Payment.user_id == user.id)
        rows = (await db.scalars(stmt)).all()
        return ok([PaymentOut.model_validate(p).model_dump(mode="json") for p in rows])

    @app.get("/api/v1/payments/{payment_id}")
    async def get_payment(payment_id: UUID, user: TokenUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
        p = await db.get(Payment, payment_id)
        if not p:
            raise NotFoundError("Payment not found.")
        if user.role == "customer" and p.user_id != user.id:
            raise ForbiddenError("Not allowed.")
        return ok(PaymentOut.model_validate(p).model_dump(mode="json"))

    @app.post("/api/v1/payments/webhook")
    async def webhook(payload: WebhookReq, request: Request, x_webhook_signature: str | None = Header(default=None), db: AsyncSession = Depends(get_db)):
        provider = get_provider(payload.provider)
        if x_webhook_signature and not provider.verify_signature(await request.body(), x_webhook_signature):
            raise UnauthorizedError("Invalid webhook signature.")
        res = await _process_webhook_logic(db, payload)
        return ok(res, "Webhook processed")

    @app.post("/api/v1/payments/{payment_id}/mock-complete")
    async def mock_complete(payment_id: UUID, payload: MockCompleteReq, user: TokenUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
        p = await db.get(Payment, payment_id)
        if not p:
            raise NotFoundError("Payment not found.")
        if user.role == "customer" and p.user_id != user.id:
            raise ForbiddenError("Not allowed.")
        wh = WebhookReq(event_id=f"mock_{uuid4().hex}", provider=p.provider, transaction_id=p.transaction_id, status=payload.outcome, amount=p.amount)
        res = await _process_webhook_logic(db, wh)
        await db.refresh(p)
        return ok({"payment": PaymentOut.model_validate(p).model_dump(mode="json"), "webhook_result": res}, f"Payment marked as {payload.outcome}")

    @app.post("/api/v1/payments/{payment_id}/refund")
    async def refund_payment(payment_id: UUID, payload: RefundReq = RefundReq(), user: TokenUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
        p = await db.get(Payment, payment_id)
        if not p:
            raise NotFoundError("Payment not found.")
        if user.role == "customer" and p.user_id != user.id:
            raise ForbiddenError("Not allowed.")
        if p.status != PaymentStatus.SUCCESSFUL:
            raise BadRequestError("Only successful payments can be refunded.")
        provider = get_provider(p.provider)
        ref_res = await provider.refund(p.transaction_id, p.amount, payload.reason or "")
        p.status = PaymentStatus.REFUNDED
        p.refunded_at = datetime.now(timezone.utc)
        p.metadata_ = {**(p.metadata_ or {}), "refund": ref_res}
        await db.commit()
        await db.refresh(p)
        await event_bus.publish("payment.refunded", {
            "payment_id": str(p.id),
            "booking_id": str(p.booking_id),
            "booking_reference": p.booking_reference,
            "amount": str(p.amount),
            "currency": p.currency,
            "holder_email": p.holder_email,
        })
        return ok(PaymentOut.model_validate(p).model_dump(mode="json"), "Payment refunded")

    @app.get("/api/v1/admin/payments")
    async def admin_payments(status: PaymentStatus | None = None, _: TokenUser = Depends(require_roles("admin")), db: AsyncSession = Depends(get_db)):
        stmt = select(Payment).order_by(Payment.created_at.desc())
        if status:
            stmt = stmt.where(Payment.status == status)
        rows = (await db.scalars(stmt)).all()
        return ok([PaymentOut.model_validate(p).model_dump(mode="json") for p in rows])

    @app.get("/internal/stats")
    async def internal_stats(db: AsyncSession = Depends(get_db)):
        rev = await db.scalar(select(func.coalesce(func.sum(Payment.amount), Decimal("0.00"))).where(Payment.status == PaymentStatus.SUCCESSFUL)) or Decimal("0.00")
        return {"total_revenue": float(rev)}

    return app


app = create_app()
