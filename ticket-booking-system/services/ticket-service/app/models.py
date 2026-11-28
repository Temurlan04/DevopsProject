import enum
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, Enum, Float, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from shared.db import ServiceBase, TimestampMixin, UUIDMixin


class TicketStatus(str, enum.Enum):
    VALID = "valid"
    USED = "used"
    CANCELLED = "cancelled"
    REFUNDED = "refunded"


class Ticket(UUIDMixin, TimestampMixin, ServiceBase):
    __tablename__ = "tickets"

    booking_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    booking_item_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), unique=True, nullable=False)
    event_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    seat_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    ticket_number: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    qr_code: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[TicketStatus] = mapped_column(
        Enum(TicketStatus, name="ticket_status_enum", values_callable=lambda e: [m.value for m in e]),
        default=TicketStatus.VALID,
        nullable=False,
        index=True,
    )
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    validated_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid(as_uuid=True), nullable=True)

    # Immutable snapshots copied from booking.confirmed event
    booking_reference: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    event_title: Mapped[str] = mapped_column(String(250), nullable=False, default="")
    event_start_datetime: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    venue_name: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    venue_address: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    section: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    row_name: Mapped[str] = mapped_column(String(30), nullable=False, default="")
    seat_number: Mapped[str] = mapped_column(String(30), nullable=False, default="")
    category_name: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    price: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="USD")
    holder_name: Mapped[str] = mapped_column(String(150), nullable=False, default="")
