from datetime import datetime
from decimal import Decimal
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.booking import BookingStatus


class BookingSeatSelection(BaseModel):
    seat_id: UUID
    ticket_category_id: Optional[UUID] = None


class BookingCreate(BaseModel):
    event_id: UUID
    seats: List[BookingSeatSelection] = Field(..., min_length=1, max_length=10)


class BookingItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    seat_id: UUID
    ticket_category_id: UUID
    price: Decimal
    ticket_code: str
    section: Optional[str] = None
    row_name: Optional[str] = None
    seat_number: Optional[str] = None
    category_name: Optional[str] = None


class BookingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    event_id: UUID
    booking_reference: str
    status: BookingStatus
    subtotal: Decimal
    discount_amount: Decimal
    service_fee: Decimal
    total_amount: Decimal
    currency: str
    expires_at: datetime
    confirmed_at: Optional[datetime] = None
    cancelled_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    event_title: Optional[str] = None
    event_start_datetime: Optional[datetime] = None
    venue_name: Optional[str] = None
    items: List[BookingItemOut] = []
