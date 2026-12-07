from decimal import Decimal

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.sql import func

from app.core.config import settings
from app.models.commission_settings import CommissionSettings
from app.models.user import User


def get_commission_settings(db: Session) -> CommissionSettings:
    commission_settings = db.get(CommissionSettings, 1)
    if commission_settings is not None:
        return commission_settings

    commission_settings = CommissionSettings(
        id=1,
        customer_rate=Decimal("0"),
        vendor_rate=settings.VENDOR_COMMISSION_PERCENT,
    )
    db.add(commission_settings)
    try:
        db.commit()
        db.refresh(commission_settings)
    except IntegrityError:
        db.rollback()
        commission_settings = db.get(CommissionSettings, 1)
        if commission_settings is None:
            raise
    return commission_settings


def update_commission_settings(
    db: Session,
    *,
    customer_rate: Decimal,
    vendor_rate: Decimal,
    admin: User,
) -> CommissionSettings:
    commission_settings = get_commission_settings(db)
    commission_settings.customer_rate = customer_rate
    commission_settings.vendor_rate = vendor_rate
    commission_settings.updated_by_id = admin.id
    commission_settings.updated_at = func.now()
    db.commit()
    db.refresh(commission_settings)
    return commission_settings
