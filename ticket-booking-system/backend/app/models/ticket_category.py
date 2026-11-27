import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, CheckConstraint, DateTime, Enum, ForeignKey, Integer, Numeric, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.models.seat import SeatType


class TicketCategory(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ticket_categories"
    __table_args__ = (
        CheckConstraint("price >= 0", name="ticket_category_price_non_negative"),
        CheckConstraint("quantity >= 0", name="ticket_category_quantity_non_negative"),
        CheckConstraint("sale_end > sale_start", name="ticket_category_sale_window_valid"),
    )

    event_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    seat_type: Mapped[SeatType] = mapped_column(
        Enum(SeatType, name="seat_type_enum", values_callable=lambda e: [m.value for m in e]),
        default=SeatType.STANDARD,
        nullable=False,
    )
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="USD")
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    sale_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    sale_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    event = relationship("Event", back_populates="ticket_categories")
