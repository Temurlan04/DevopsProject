from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Header, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.exceptions import ForbiddenError, NotFoundError, UnauthorizedError
from app.db.session import get_db
from app.models.payment import Payment
from app.models.user import User, UserRole
from app.schemas.common import ok
from app.schemas.payment import MockCompleteRequest, PaymentCreate, PaymentOut, RefundRequest, WebhookPayload
from app.services import payment_service
from app.services.payments.factory import get_payment_provider

router = APIRouter(prefix="/payments", tags=["Payments"])


@router.post("", status_code=status.HTTP_201_CREATED)
async def initiate_payment(
    payload: PaymentCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    payment = await payment_service.create_payment(db, current_user, payload)
    return ok(PaymentOut.model_validate(payment).model_dump(mode="json"), "Payment session created")


@router.get("")
async def list_my_payments(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Payment).order_by(Payment.created_at.desc())
    if current_user.role == UserRole.CUSTOMER:
        stmt = stmt.where(Payment.user_id == current_user.id)
    payments = (await db.scalars(stmt)).all()
    return ok([PaymentOut.model_validate(p).model_dump(mode="json") for p in payments])


@router.get("/{payment_id}")
async def get_payment(
    payment_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    payment = await db.get(Payment, payment_id)
    if not payment:
        raise NotFoundError("Payment not found.")
    if current_user.role == UserRole.CUSTOMER and payment.user_id != current_user.id:
        raise ForbiddenError("Not authorized to view this payment.")
    return ok(PaymentOut.model_validate(payment).model_dump(mode="json"))


@router.post("/webhook")
async def payment_webhook(
    payload: WebhookPayload,
    request: Request,
    x_webhook_signature: str | None = Header(default=None),
    db: AsyncSession = Depends(get_db),
):
    provider = get_payment_provider(payload.provider)
    raw_body = await request.body()
    if x_webhook_signature and not provider.verify_webhook_signature(raw_body, x_webhook_signature):
        raise UnauthorizedError("Invalid webhook signature.")

    result = await payment_service.process_payment_webhook(db, payload)
    return ok(result, "Webhook processed")


@router.post("/{payment_id}/mock-complete")
async def mock_complete_payment(
    payment_id: UUID,
    payload: MockCompleteRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Development helper allowing the frontend mock checkout to simulate instant payment success/failure."""
    payment = await db.get(Payment, payment_id)
    if not payment:
        raise NotFoundError("Payment not found.")
    if current_user.role == UserRole.CUSTOMER and payment.user_id != current_user.id:
        raise ForbiddenError("Not authorized.")

    webhook_payload = WebhookPayload(
        event_id=f"mock_evt_{uuid4().hex}",
        provider=payment.provider,
        transaction_id=payment.transaction_id,
        status=payload.outcome,
        amount=payment.amount,
    )
    result = await payment_service.process_payment_webhook(db, webhook_payload)
    await db.refresh(payment)
    return ok(
        {
            "payment": PaymentOut.model_validate(payment).model_dump(mode="json"),
            "webhook_result": result,
        },
        f"Mock payment marked as {payload.outcome}",
    )


@router.post("/{payment_id}/refund")
async def refund_payment(
    payment_id: UUID,
    payload: RefundRequest = RefundRequest(),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    payment = await payment_service.refund_payment(db, payment_id, current_user, reason=payload.reason or "")
    return ok(PaymentOut.model_validate(payment).model_dump(mode="json"), "Payment refunded successfully")
