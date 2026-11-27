import enum
import uuid

from sqlalchemy import Boolean, Enum, Float, ForeignKey, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class SeatType(str, enum.Enum):
    STANDARD = "standard"
    VIP = "vip"
    PREMIUM = "premium"
    DISABLED = "disabled"
    STANDING = "standing"


class Seat(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "seats"
    __table_args__ = (
        UniqueConstraint("venue_id", "section", "row_name", "seat_number", name="uq_venue_section_row_seat"),
    )

    venue_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("venues.id", ondelete="CASCADE"), nullable=False, index=True
    )
    section: Mapped[str] = mapped_column(String(80), nullable=False)
    row_name: Mapped[str] = mapped_column(String(30), nullable=False)
    seat_number: Mapped[str] = mapped_column(String(30), nullable=False)
    seat_type: Mapped[SeatType] = mapped_column(
        Enum(SeatType, name="seat_type_enum", values_callable=lambda e: [m.value for m in e]),
        default=SeatType.STANDARD,
        nullable=False,
    )
    position_x: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    position_y: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    venue = relationship("Venue", back_populates="seats")
