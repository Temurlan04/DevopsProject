from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, ForbiddenError, NotFoundError
from app.models.booking import Booking, BookingStatus
from app.models.payment import Payment, PaymentStatus, PaymentWebhookEvent
from app.models.ticket import Ticket, TicketStatus
from app.models.user import User, UserRole
from app.schemas.payment import PaymentCreate, WebhookPayload
from app.services.booking_service import get_booking_with_relations
from app.services.email.service import email_service
from app.services.payments.factory import get_payment_provider
from app.services.seat_lock_service import release_seat_locks
from app.services.ticket_service import generate_tickets_for_booking


async def create_payment(db: AsyncSession, user: User, payload: PaymentCreate) -> Payment:
    booking = await get_booking_with_relations(db, payload.booking_id)
    if user.role == UserRole.CUSTOMER and booking.user_id != user.id:
        raise ForbiddenError("You can only pay for your own bookings.")
    if booking.status != BookingStatus.PENDING:
        raise BadRequestError(f"Booking is in '{booking.status.value}' status and cannot be paid.")

    now = datetime.now(timezone.utc)
    exp = booking.expires_at if booking.expires_at.tzinfo else booking.expires_at.replace(tzinfo=timezone.utc)
    if exp <= now:
        booking.status = BookingStatus.EXPIRED
        for item in booking.items:
            item.is_active_reservation = False
        await db.commit()
        await release_seat_locks(booking.event_id, [i.seat_id for i in booking.items])
        raise BadRequestError("Booking reservation timer has expired. Please select seats again.")

    provider = get_payment_provider(payload.provider)
    init_res = await provider.create_payment(
        booking_id=str(booking.id),
        booking_reference=booking.booking_reference,
        amount=booking.total_amount,
        currency=booking.currency,
        return_url=payload.return_url,
    )

    payment = Payment(
        booking_id=booking.id,
        user_id=user.id,
        provider=provider.name,
        transaction_id=init_res.transaction_id,
        amount=booking.total_amount,
        currency=booking.currency,
        status=PaymentStatus.PENDING,
        payment_url=init_res.payment_url,
        metadata_=init_res.metadata,
    )
    db.add(payment)
    await db.commit()
    await db.refresh(payment)
    return payment


async def process_payment_webhook(db: AsyncSession, payload: WebhookPayload) -> dict:
    # Idempotency check
    existing_event = await db.scalar(
        select(PaymentWebhookEvent).where(
            PaymentWebhookEvent.provider == payload.provider,
            PaymentWebhookEvent.external_event_id == payload.event_id,
        )
    )
    if existing_event:
        return {"idempotent_replay": True, "transaction_id": payload.transaction_id}

    payment = await db.scalar(select(Payment).where(Payment.transaction_id == payload.transaction_id))
    if not payment:
        raise NotFoundError(f"Payment with transaction_id '{payload.transaction_id}' not found.")

    booking = await get_booking_with_relations(db, payment.booking_id)
    now = datetime.now(timezone.utc)

    db.add(
        PaymentWebhookEvent(
            provider=payload.provider,
            external_event_id=payload.event_id,
            transaction_id=payload.transaction_id,
            event_type=payload.status,
            payload=payload.model_dump(mode="json"),
            processed_at=now,
        )
    )

    incoming = payload.status.lower()
    if incoming == "successful":
        if payment.status != PaymentStatus.SUCCESSFUL:
            payment.status = PaymentStatus.SUCCESSFUL
            payment.paid_at = now
            booking.status = BookingStatus.CONFIRMED
            booking.confirmed_at = now
            await generate_tickets_for_booking(db, booking)
            await release_seat_locks(booking.event_id, [i.seat_id for i in booking.items])
            await db.commit()
            if booking.user:
                await email_service.send_template(
                    booking.user.email,
                    f"Payment Successful - {booking.booking_reference}",
                    "payment_success.html",
                    {
                        "transaction_id": payment.transaction_id,
                        "amount": str(payment.amount),
                        "currency": payment.currency,
                        "booking_reference": booking.booking_reference,
                    },
                )
                await email_service.send_template(
                    booking.user.email,
                    f"Booking Confirmed & Tickets Ready - {booking.booking_reference}",
                    "booking_confirmation.html",
                    {
                        "booking_reference": booking.booking_reference,
                        "event_title": booking.event.title if booking.event else "Event",
                        "total_amount": str(booking.total_amount),
                        "currency": booking.currency,
                    },
                )
        else:
            await db.commit()
    elif incoming in ("failed", "cancelled"):
        payment.status = PaymentStatus.FAILED if incoming == "failed" else PaymentStatus.CANCELLED
        if booking.status == BookingStatus.PENDING:
            booking.status = BookingStatus.EXPIRED
            for item in booking.items:
                item.is_active_reservation = False
            await release_seat_locks(booking.event_id, [i.seat_id for i in booking.items])
        await db.commit()
        if booking.user:
            await email_service.send_template(
                booking.user.email,
                f"Payment Failed - {booking.booking_reference}",
                "payment_failure.html",
                {"booking_reference": booking.booking_reference},
            )
    else:
        await db.commit()

    return {"idempotent_replay": False, "transaction_id": payment.transaction_id, "status": payment.status.value}


async def refund_payment(db: AsyncSession, payment_id: UUID, actor: User, reason: str = "") -> Payment:
    payment = await db.get(Payment, payment_id)
    if not payment:
        raise NotFoundError("Payment not found.")
    if actor.role == UserRole.CUSTOMER and payment.user_id != actor.id:
        raise ForbiddenError("You can only request a refund for your own payment.")
    if payment.status != PaymentStatus.SUCCESSFUL:
        raise BadRequestError(f"Only successful payments can be refunded (current: {payment.status.value}).")

    provider = get_payment_provider(payment.provider)
    refund_res = await provider.refund(payment.transaction_id, payment.amount, reason=reason)

    now = datetime.now(timezone.utc)
    payment.status = PaymentStatus.REFUNDED
    payment.refunded_at = now
    payment.metadata_ = {**(payment.metadata_ or {}), "refund": refund_res.metadata, "refund_id": refund_res.refund_id}

    booking = await get_booking_with_relations(db, payment.booking_id)
    booking.status = BookingStatus.REFUNDED
    booking.cancelled_at = now
    seat_ids = []
    for item in booking.items:
        item.is_active_reservation = False
        seat_ids.append(item.seat_id)

    tickets = (await db.scalars(select(Ticket).where(Ticket.booking_id == booking.id))).all()
    for t in tickets:
        t.status = TicketStatus.REFUNDED
        t.cancelled_at = now

    await db.commit()
    await release_seat_locks(booking.event_id, seat_ids)

    if booking.user:
        await email_service.send_template(
            booking.user.email,
            f"Refund Confirmed - {booking.booking_reference}",
            "refund_confirmation.html",
            {"amount": str(payment.amount), "currency": payment.currency, "booking_reference": booking.booking_reference},
        )
    await db.refresh(payment)
    return payment
