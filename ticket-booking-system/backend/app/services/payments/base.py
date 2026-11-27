from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Dict, Optional


@dataclass
class PaymentInitResult:
    transaction_id: str
    payment_url: str
    status: str
    metadata: Dict[str, Any]


@dataclass
class RefundResult:
    refund_id: str
    status: str
    metadata: Dict[str, Any]


class PaymentProvider(ABC):
    name: str = "base"

    @abstractmethod
    async def create_payment(
        self,
        booking_id: str,
        booking_reference: str,
        amount: Decimal,
        currency: str,
        return_url: Optional[str] = None,
    ) -> PaymentInitResult:
        raise NotImplementedError

    @abstractmethod
    async def check_status(self, transaction_id: str) -> str:
        raise NotImplementedError

    @abstractmethod
    async def refund(self, transaction_id: str, amount: Decimal, reason: str = "") -> RefundResult:
        raise NotImplementedError

    @abstractmethod
    def verify_webhook_signature(self, raw_body: bytes, signature: Optional[str]) -> bool:
        raise NotImplementedError
