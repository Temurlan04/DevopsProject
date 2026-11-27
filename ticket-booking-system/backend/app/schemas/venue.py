from datetime import datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.seat import SeatType


class VenueCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    address: str = Field(..., min_length=2, max_length=300)
    city: str = Field(..., min_length=2, max_length=120)
    country: str = Field(..., min_length=2, max_length=120)
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    capacity: int = Field(0, ge=0)
    description: Optional[str] = None
    image_url: Optional[str] = None


class VenueUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=200)
    address: Optional[str] = None
    city: Optional[str] = None
    country: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    capacity: Optional[int] = Field(None, ge=0)
    description: Optional[str] = None
    image_url: Optional[str] = None


class VenueOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    address: str
    city: str
    country: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    capacity: int
    description: Optional[str] = None
    image_url: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class SeatCreate(BaseModel):
    section: str = Field(..., min_length=1, max_length=80)
    row_name: str = Field(..., min_length=1, max_length=30)
    seat_number: str = Field(..., min_length=1, max_length=30)
    seat_type: SeatType = SeatType.STANDARD
    position_x: float = 0.0
    position_y: float = 0.0
    is_active: bool = True


class SeatBulkCreate(BaseModel):
    seats: List[SeatCreate]


class SeatUpdate(BaseModel):
    section: Optional[str] = None
    row_name: Optional[str] = None
    seat_number: Optional[str] = None
    seat_type: Optional[SeatType] = None
    position_x: Optional[float] = None
    position_y: Optional[float] = None
    is_active: Optional[bool] = None


class SeatOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    venue_id: UUID
    section: str
    row_name: str
    seat_number: str
    seat_type: SeatType
    position_x: float
    position_y: float
    is_active: bool


class EventSeatOut(SeatOut):
    status: str  # available | reserved | sold | disabled
    ticket_category_id: Optional[UUID] = None
    price: Optional[float] = None
    currency: str = "USD"
