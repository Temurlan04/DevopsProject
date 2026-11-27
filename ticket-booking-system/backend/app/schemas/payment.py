from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.models.payment import PaymentStatus


class PaymentCreate(BaseModel):
    booking_id: UUID
    provider: Optional[str] = None
    return_url: Optional[str] = None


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


class WebhookPayload(BaseModel):
    event_id: str
    provider: str = "mock"
    transaction_id: str
    status: str  # successful | failed | cancelled | refunded
    amount: Optional[Decimal] = None
    metadata: Dict[str, Any] = {}


class MockCompleteRequest(BaseModel):
    outcome: str = "successful"  # successful | failed


class RefundRequest(BaseModel):
    reason: Optional[str] = "Customer requested refund"
