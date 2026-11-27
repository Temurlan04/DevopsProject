from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.models.ticket import TicketStatus


class TicketOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    booking_id: UUID
    booking_item_id: UUID
    event_id: UUID
    user_id: UUID
    seat_id: UUID
    ticket_number: str
    qr_code: str
    qr_image_base64: Optional[str] = None
    status: TicketStatus
    issued_at: datetime
    used_at: Optional[datetime] = None
    cancelled_at: Optional[datetime] = None
    validated_by_id: Optional[UUID] = None
    event_title: Optional[str] = None
    event_start_datetime: Optional[datetime] = None
    venue_name: Optional[str] = None
    venue_address: Optional[str] = None
    section: Optional[str] = None
    row_name: Optional[str] = None
    seat_number: Optional[str] = None
    category_name: Optional[str] = None
    price: Optional[float] = None
    currency: str = "USD"
    booking_reference: Optional[str] = None
    holder_name: Optional[str] = None


class TicketValidateRequest(BaseModel):
    code: str  # Either QR token (TBS.xxx.yyy) or ticket_number (TKT-XXXX)
    event_id: Optional[UUID] = None
    mark_as_used: bool = False


class TicketValidateResponse(BaseModel):
    valid: bool
    reason: str
    ticket: Optional[TicketOut] = None
