from abc import ABC, abstractmethod
from decimal import Decimal
import hashlib
import hmac
import os
from typing import Optional
from uuid import uuid4

from shared.responses import BadRequestError


class PaymentProvider(ABC):
    name: str = "base"

    @abstractmethod
    async def create_payment(self, booking_id: str, amount: Decimal, currency: str) -> dict:
        raise NotImplementedError

    @abstractmethod
    async def refund(self, transaction_id: str, amount: Decimal, reason: str = "") -> dict:
        raise NotImplementedError

    @abstractmethod
    def verify_signature(self, raw_body: bytes, signature: Optional[str]) -> bool:
        raise NotImplementedError


class MockPaymentProvider(PaymentProvider):
    name = "mock"

    async def create_payment(self, booking_id: str, amount: Decimal, currency: str) -> dict:
        tx = f"MOCK-TX-{uuid4().hex[:12].upper()}"
        frontend = os.getenv("FRONTEND_URL", "http://localhost:3000")
        return {"transaction_id": tx, "payment_url": f"{frontend}/payment/result?booking_id={booking_id}&tx={tx}"}

    async def refund(self, transaction_id: str, amount: Decimal, reason: str = "") -> dict:
        return {"refund_id": f"MOCK-REF-{uuid4().hex[:10].upper()}", "original_tx": transaction_id, "reason": reason}

    def verify_signature(self, raw_body: bytes, signature: Optional[str]) -> bool:
        if not signature:
            return True
        secret = os.getenv("PAYMENT_SECRET_KEY", "mock_webhook_secret_key").encode()
        expected = hmac.new(secret, raw_body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, signature)


# Add StripeProvider, PaymeProvider, ClickProvider, UzumBankProvider, PayPalProvider here
PROVIDERS: dict[str, type[PaymentProvider]] = {"mock": MockPaymentProvider}


def get_provider(name: Optional[str] = None) -> PaymentProvider:
    key = (name or os.getenv("PAYMENT_PROVIDER", "mock")).lower()
    cls = PROVIDERS.get(key)
    if not cls:
        raise BadRequestError(f"Unsupported payment provider '{key}'.")
    return cls()
