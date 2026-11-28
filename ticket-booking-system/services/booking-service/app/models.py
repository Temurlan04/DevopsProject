import enum
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Index, Numeric, String, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from shared.db import ServiceBase, TimestampMixin, UUIDMixin


class BookingStatus(str, enum.Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    EXPIRED = "expired"
    CANCELLED = "cancelled"
    REFUNDED = "refunded"
    PARTIALLY_REFUNDED = "partially_refunded"


class Booking(UUIDMixin, TimestampMixin, ServiceBase):
    __tablename__ = "bookings"

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    event_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    booking_reference: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    status: Mapped[BookingStatus] = mapped_column(
        Enum(BookingStatus, name="booking_status_enum", values_callable=lambda e: [m.value for m in e]),
        default=BookingStatus.PENDING,
        nullable=False,
        index=True,
    )
    subtotal: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    discount_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    service_fee: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="USD")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Immutable cross-service snapshots (eliminates cross-DB joins)
    holder_name: Mapped[str] = mapped_column(String(150), nullable=False, default="")
    holder_email: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    event_title: Mapped[str] = mapped_column(String(250), nullable=False, default="")
    event_start_datetime: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    venue_name: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    venue_address: Mapped[str] = mapped_column(String(300), nullable=False, default="")

    items = relationship("BookingItem", back_populates="booking", cascade="all, delete-orphan")


class BookingItem(UUIDMixin, TimestampMixin, ServiceBase):
    __tablename__ = "booking_items"
    __table_args__ = (
        Index(
            "uq_active_event_seat",
            "event_id",
            "seat_id",
            unique=True,
            postgresql_where=text("is_active_reservation = true"),
            sqlite_where=text("is_active_reservation = 1"),
        ),
    )

    booking_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("bookings.id", ondelete="CASCADE"), nullable=False, index=True)
    event_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    seat_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    ticket_category_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    ticket_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    is_active_reservation: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Seat & category snapshots
    section: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    row_name: Mapped[str] = mapped_column(String(30), nullable=False, default="")
    seat_number: Mapped[str] = mapped_column(String(30), nullable=False, default="")
    category_name: Mapped[str] = mapped_column(String(120), nullable=False, default="")

    booking = relationship("Booking", back_populates="items")
