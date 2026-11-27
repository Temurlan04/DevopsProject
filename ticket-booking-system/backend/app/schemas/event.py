from datetime import datetime
from decimal import Decimal
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.event import EventStatus
from app.models.seat import SeatType
from app.schemas.venue import VenueOut


class TicketCategoryCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    description: Optional[str] = None
    seat_type: SeatType = SeatType.STANDARD
    price: Decimal = Field(..., ge=0)
    currency: str = Field("USD", max_length=10)
    quantity: int = Field(..., ge=0)
    sale_start: datetime
    sale_end: datetime
    is_active: bool = True

    @model_validator(mode="after")
    def check_dates(self):
        if self.sale_end <= self.sale_start:
            raise ValueError("sale_end must be after sale_start")
        return self


class TicketCategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    event_id: UUID
    name: str
    description: Optional[str] = None
    seat_type: SeatType
    price: Decimal
    currency: str
    quantity: int
    sale_start: datetime
    sale_end: datetime
    is_active: bool


class EventCreate(BaseModel):
    venue_id: UUID
    title: str = Field(..., min_length=3, max_length=250)
    description: str = Field(..., min_length=10)
    category: str = Field(..., min_length=2, max_length=100)
    image_url: Optional[str] = None
    start_datetime: datetime
    end_datetime: datetime
    age_limit: Optional[int] = Field(None, ge=0)
    language: str = Field("English", max_length=60)
    terms_and_conditions: Optional[str] = None
    ticket_categories: Optional[List[TicketCategoryCreate]] = None

    @model_validator(mode="after")
    def check_dates(self):
        if self.end_datetime <= self.start_datetime:
            raise ValueError("end_datetime must be after start_datetime")
        return self


class EventUpdate(BaseModel):
    venue_id: Optional[UUID] = None
    title: Optional[str] = Field(None, min_length=3, max_length=250)
    description: Optional[str] = None
    category: Optional[str] = None
    image_url: Optional[str] = None
    start_datetime: Optional[datetime] = None
    end_datetime: Optional[datetime] = None
    age_limit: Optional[int] = Field(None, ge=0)
    language: Optional[str] = None
    terms_and_conditions: Optional[str] = None


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organizer_id: UUID
    venue_id: UUID
    title: str
    slug: str
    description: str
    category: str
    image_url: Optional[str] = None
    start_datetime: datetime
    end_datetime: datetime
    status: EventStatus
    age_limit: Optional[int] = None
    language: str
    terms_and_conditions: Optional[str] = None
    rejection_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    venue: Optional[VenueOut] = None
    ticket_categories: List[TicketCategoryOut] = []
    min_price: Optional[float] = None
    available_seats_count: Optional[int] = None


class EventRejectRequest(BaseModel):
    reason: Optional[str] = "Does not meet platform guidelines"
