from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum as SqlEnum,
    ForeignKey,
    Integer,
    Numeric,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from app.core.commerce import BookingStatus, CatalogItemType
from app.database import Base
from app.models.user import User
from app.models.event import Event


class Booking(Base):
    __tablename__ = "bookings"
    __table_args__ = (
        CheckConstraint(
            "(item_type = 'package' AND package_id IS NOT NULL "
            "AND service_listing_id IS NULL) OR "
            "(item_type = 'service' AND package_id IS NULL "
            "AND service_listing_id IS NOT NULL)",
            name="ck_booking_product_matches_type",
        ),
        CheckConstraint("quantity > 0", name="ck_booking_quantity_positive"),
        CheckConstraint(
            "unit_price >= 0 AND total_price >= 0",
            name="ck_booking_prices_nonnegative",
        ),
        CheckConstraint(
            "vendor_status IN ('not_applicable', 'pending', 'accepted', "
            "'declined', 'completed', 'cancelled')",
            name="ck_booking_vendor_status",
        ),
        CheckConstraint(
            "commission_rate >= 0 AND commission_rate <= 100 "
            "AND commission_amount >= 0 "
            "AND commission_status IN ('pending', 'due', 'settled', 'void')",
            name="ck_booking_commission",
        ),
        CheckConstraint(
            "customer_commission_rate >= 0 AND customer_commission_rate <= 100 "
            "AND customer_commission_amount >= 0",
            name="ck_booking_customer_commission",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    organizer_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    vendor_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    event_id: Mapped[int] = mapped_column(
        ForeignKey("events.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    item_type: Mapped[CatalogItemType] = mapped_column(
        SqlEnum(
            CatalogItemType,
            name="booking_item_type",
            native_enum=False,
            create_constraint=True,
            values_callable=lambda types: [item_type.value for item_type in types],
        ),
        nullable=False,
    )
    package_id: Mapped[int | None] = mapped_column(
        ForeignKey("packages.id", ondelete="RESTRICT"), index=True
    )
    service_listing_id: Mapped[int | None] = mapped_column(
        ForeignKey("service_listings.id", ondelete="RESTRICT"), index=True
    )
    item_title: Mapped[str] = mapped_column(String(150), nullable=False)
    price_unit: Mapped[str] = mapped_column(String(20), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    total_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    vendor_status: Mapped[str] = mapped_column(
        String(20),
        default="not_applicable",
        server_default="not_applicable",
        nullable=False,
    )
    commission_rate: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("0"), server_default="0", nullable=False
    )
    commission_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0"), server_default="0", nullable=False
    )
    customer_commission_rate: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("0"), server_default="0", nullable=False
    )
    customer_commission_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0"), server_default="0", nullable=False
    )
    commission_status: Mapped[str] = mapped_column(
        String(20), default="pending", server_default="pending", nullable=False
    )
    status: Mapped[BookingStatus] = mapped_column(
        SqlEnum(
            BookingStatus,
            name="booking_status",
            native_enum=False,
            create_constraint=True,
            values_callable=lambda statuses: [status.value for status in statuses],
        ),
        default=BookingStatus.REQUESTED,
        server_default=BookingStatus.REQUESTED.value,
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    customer: Mapped[User] = relationship(
        foreign_keys=[customer_id], lazy="joined"
    )
    organizer: Mapped[User | None] = relationship(
        foreign_keys=[organizer_id], lazy="joined"
    )
    vendor: Mapped[User | None] = relationship(
        foreign_keys=[vendor_id], lazy="joined"
    )
    event: Mapped[Event] = relationship(foreign_keys=[event_id], lazy="joined")

    @property
    def customer_name(self) -> str:
        return self.customer.full_name

    @property
    def customer_email(self) -> str:
        return self.customer.email

    @property
    def organizer_name(self) -> str | None:
        return self.organizer.full_name if self.organizer else None

    @property
    def vendor_name(self) -> str | None:
        if self.vendor is None:
            return None
        profile = self.vendor.vendor_profile
        return profile.business_name if profile else self.vendor.full_name

    @property
    def vendor_phone(self) -> str | None:
        profile = self.vendor.vendor_profile if self.vendor else None
        return profile.phone if profile else None

    @property
    def event_title(self) -> str:
        return self.event.title

    @property
    def event_date(self) -> datetime:
        return self.event.event_date

    @property
    def event_venue(self) -> str:
        return self.event.venue

    @property
    def customer_phone(self) -> str | None:
        return self.event.customer_phone
