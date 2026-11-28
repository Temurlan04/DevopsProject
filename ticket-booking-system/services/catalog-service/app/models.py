import enum
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, DateTime, Enum, Float, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from shared.db import ServiceBase, SoftDeleteMixin, TimestampMixin, UUIDMixin


class SeatType(str, enum.Enum):
    STANDARD = "standard"
    VIP = "vip"
    PREMIUM = "premium"
    DISABLED = "disabled"
    STANDING = "standing"


class EventStatus(str, enum.Enum):
    DRAFT = "draft"
    PENDING_APPROVAL = "pending_approval"
    PUBLISHED = "published"
    CANCELLED = "cancelled"
    COMPLETED = "completed"
    REJECTED = "rejected"


class Venue(UUIDMixin, TimestampMixin, SoftDeleteMixin, ServiceBase):
    __tablename__ = "venues"

    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    address: Mapped[str] = mapped_column(String(300), nullable=False)
    city: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    country: Mapped[str] = mapped_column(String(120), nullable=False)
    latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    image_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    seats = relationship("Seat", back_populates="venue", cascade="all, delete-orphan")
    events = relationship("Event", back_populates="venue")


class Seat(UUIDMixin, TimestampMixin, ServiceBase):
    __tablename__ = "seats"
    __table_args__ = (UniqueConstraint("venue_id", "section", "row_name", "seat_number", name="uq_venue_seat"),)

    venue_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("venues.id", ondelete="CASCADE"), nullable=False, index=True)
    section: Mapped[str] = mapped_column(String(80), nullable=False)
    row_name: Mapped[str] = mapped_column(String(30), nullable=False)
    seat_number: Mapped[str] = mapped_column(String(30), nullable=False)
    seat_type: Mapped[SeatType] = mapped_column(Enum(SeatType, name="seat_type_enum", values_callable=lambda e: [m.value for m in e]), default=SeatType.STANDARD, nullable=False)
    position_x: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    position_y: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    venue = relationship("Venue", back_populates="seats")


class Event(UUIDMixin, TimestampMixin, SoftDeleteMixin, ServiceBase):
    __tablename__ = "events"

    # Plain UUID referencing Auth Service user (no cross-DB foreign key)
    organizer_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    venue_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("venues.id", ondelete="RESTRICT"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    slug: Mapped[str] = mapped_column(String(280), unique=True, nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    image_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    start_datetime: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    end_datetime: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[EventStatus] = mapped_column(Enum(EventStatus, name="event_status_enum", values_callable=lambda e: [m.value for m in e]), default=EventStatus.DRAFT, nullable=False, index=True)
    age_limit: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    language: Mapped[str] = mapped_column(String(60), nullable=False, default="English")
    terms_and_conditions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    venue = relationship("Venue", back_populates="events")
    ticket_categories = relationship("TicketCategory", back_populates="event", cascade="all, delete-orphan")


class TicketCategory(UUIDMixin, TimestampMixin, ServiceBase):
    __tablename__ = "ticket_categories"

    event_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    seat_type: Mapped[SeatType] = mapped_column(Enum(SeatType, name="seat_type_enum", values_callable=lambda e: [m.value for m in e]), default=SeatType.STANDARD, nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="USD")
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    sale_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    sale_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    event = relationship("Event", back_populates="ticket_categories")
