from decimal import Decimal

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.models.category import Category
from app.models.service_listing import ServiceListing
from app.models.user import User
from app.models.vendor_profile import VendorProfile


def get_by_id(db: Session, listing_id: int) -> ServiceListing | None:
    return db.get(ServiceListing, listing_id)


def list_listings(
    db: Session,
    *,
    category_id: int | None,
    event_category_id: int | None,
    skip: int,
    limit: int,
    include_inactive: bool = False,
) -> list[ServiceListing]:
    statement = select(ServiceListing).order_by(ServiceListing.id)
    if not include_inactive:
        statement = statement.where(
            ServiceListing.is_active.is_(True),
            ServiceListing.vendor_status == "approved",
            or_(
                ServiceListing.vendor_id.is_(None),
                ServiceListing.vendor.has(
                    and_(
                        User.is_active.is_(True),
                        User.vendor_profile.has(
                            VendorProfile.status == "approved"
                        ),
                    )
                ),
            ),
        )
    else:
        statement = statement.where(ServiceListing.vendor_id.is_(None))
    if category_id is not None:
        statement = statement.where(ServiceListing.category_id == category_id)
    if event_category_id is not None:
        statement = statement.where(
            ServiceListing.event_categories.any(Category.id == event_category_id)
        )
    statement = statement.offset(skip).limit(limit)
    return list(db.scalars(statement).all())


def create_listing(
    db: Session,
    *,
    event_categories: list[Category],
    title: str,
    description: str | None,
    category_id: int,
    organizer_id: int | None,
    price: Decimal,
    price_unit: str,
    dietary_type: str | None,
    image_url: str | None,
    vendor_id: int | None = None,
    vendor_status: str = "approved",
    is_active: bool = True,
) -> ServiceListing:
    listing = ServiceListing(
        title=title,
        description=description,
        category_id=category_id,
        organizer_id=organizer_id,
        vendor_id=vendor_id,
        vendor_status=vendor_status,
        price=price,
        price_unit=price_unit,
        dietary_type=dietary_type,
        image_url=image_url,
        is_active=is_active,
    )
    listing.event_categories = event_categories
    db.add(listing)
    db.commit()
    db.refresh(listing)
    return listing


def update_listing(
    db: Session,
    listing: ServiceListing,
    *,
    event_categories: list[Category],
    title: str,
    description: str | None,
    category_id: int,
    organizer_id: int | None,
    price: Decimal,
    price_unit: str,
    dietary_type: str | None,
    image_url: str | None,
    is_active: bool,
    vendor_status: str | None = None,
    vendor_review_note: str | None = None,
) -> ServiceListing:
    listing.title = title
    listing.description = description
    listing.category_id = category_id
    listing.organizer_id = organizer_id
    listing.price = price
    listing.price_unit = price_unit
    listing.dietary_type = dietary_type
    listing.image_url = image_url
    listing.is_active = is_active
    if vendor_status is not None:
        listing.vendor_status = vendor_status
        listing.vendor_review_note = vendor_review_note
    listing.event_categories = event_categories
    db.commit()
    db.refresh(listing)
    return listing


def delete_listing(db: Session, listing: ServiceListing) -> None:
    db.delete(listing)
    db.commit()
