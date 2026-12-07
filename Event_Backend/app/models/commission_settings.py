from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Numeric
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.database import Base


class CommissionSettings(Base):
    __tablename__ = "commission_settings"
    __table_args__ = (
        CheckConstraint("id = 1", name="ck_commission_settings_singleton"),
        CheckConstraint(
            "customer_rate >= 0 AND customer_rate <= 100 "
            "AND vendor_rate >= 0 AND vendor_rate <= 100",
            name="ck_commission_settings_rates",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, default=1)
    customer_rate: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("0"), server_default="0", nullable=False
    )
    vendor_rate: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("10"), server_default="10", nullable=False
    )
    updated_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
