from decimal import Decimal
from typing import Optional
from uuid import uuid4

from app.core.config import settings
from app.core.security import verify_hmac_sha256
from app.services.payments.base import PaymentInitResult, PaymentProvider, RefundResult


class MockPaymentProvider(PaymentProvider):
    """Development payment provider supporting instant simulation of success, failure, and refunds."""

    name = "mock"

    async def create_payment(
        self,
        booking_id: str,
        booking_reference: str,
        amount: Decimal,
        currency: str,
        return_url: Optional[str] = None,
    ) -> PaymentInitResult:
        tx_id = f"MOCK-TX-{uuid4().hex[:12].upper()}"
        target = return_url or f"{settings.FRONTEND_URL}/payment/result?booking_id={booking_id}&tx={tx_id}"
        return PaymentInitResult(
            transaction_id=tx_id,
            payment_url=target,
            status="pending",
            metadata={"provider": "mock", "booking_reference": booking_reference},
        )

    async def check_status(self, transaction_id: str) -> str:
        return "pending"

    async def refund(self, transaction_id: str, amount: Decimal, reason: str = "") -> RefundResult:
        return RefundResult(
            refund_id=f"MOCK-REF-{uuid4().hex[:10].upper()}",
            status="refunded",
            metadata={"original_transaction_id": transaction_id, "reason": reason, "amount": str(amount)},
        )

    def verify_webhook_signature(self, raw_body: bytes, signature: Optional[str]) -> bool:
        if not signature:
            return settings.ENVIRONMENT == "development"
        return verify_hmac_sha256(raw_body, signature, settings.PAYMENT_SECRET_KEY)
