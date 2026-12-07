from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.roles import UserRole
from app.core.security import hash_password
from app.models.booking import Booking
from app.models.service_listing import ServiceListing
from app.models.user import User
from app.models.vendor_profile import VendorProfile
from app.repositories import user_repository
from app.services import service_listing_service
from app.services.commerce_service import BookingNotFoundError, CommerceConflictError
from app.services.service_listing_service import (
    ListingNotFoundError,
    ListingOwnershipError,
)
from app.schemas.service_listing import ServiceListingCreate
from app.schemas.vendor import VendorRegister


class VendorAlreadyExistsError(Exception):
    pass


class VendorNotFoundError(Exception):
    pass


class VendorPermissionError(Exception):
    pass


def register_vendor(db: Session, data: VendorRegister) -> VendorProfile:
    email = str(data.email).strip().lower()
    if user_repository.get_by_email(db, email) is not None:
        raise VendorAlreadyExistsError

    user = User(
        full_name=data.full_name.strip(),
        email=email,
        hashed_password=hash_password(data.password),
        role=UserRole.VENDOR,
    )
    profile = VendorProfile(
        business_name=data.business_name.strip(),
        description=data.description.strip() if data.description else None,
        phone=data.phone.strip(),
        status="pending",
        user=user,
    )
    db.add(profile)
    try:
        db.commit()
        db.refresh(profile)
        return profile
    except IntegrityError as exc:
        db.rollback()
        raise VendorAlreadyExistsError from exc


def get_vendor_profile(db: Session, user_id: int) -> VendorProfile:
    profile = db.scalar(
        select(VendorProfile).where(VendorProfile.user_id == user_id)
    )
    if profile is None:
        raise VendorNotFoundError
    return profile


def list_vendor_profiles(db: Session) -> list[VendorProfile]:
    statement = select(VendorProfile).order_by(VendorProfile.created_at.desc())
    return list(db.scalars(statement).all())


def list_vendor_services(db: Session, vendor_id: int) -> list[ServiceListing]:
    statement = (
        select(ServiceListing)
        .where(ServiceListing.vendor_id == vendor_id)
        .order_by(ServiceListing.created_at.desc())
    )
    return list(db.scalars(statement).all())


def create_vendor_service(
    db: Session, vendor: User, data: ServiceListingCreate
) -> ServiceListing:
    profile = get_vendor_profile(db, vendor.id)
    if profile.status != "approved":
        raise VendorPermissionError(
            "Your vendor account must be approved before submitting services"
        )
    listing_data = data.model_copy(update={"organizer_id": None})
    return service_listing_service.create_listing(
        db, listing_data, vendor_id=vendor.id
    )


def update_vendor_service(
    db: Session, vendor: User, listing_id: int, data: ServiceListingCreate
) -> ServiceListing:
    profile = get_vendor_profile(db, vendor.id)
    if profile.status != "approved":
        raise VendorPermissionError(
            "Your vendor account must be approved before editing services"
        )
    try:
        return service_listing_service.update_vendor_listing(
            db,
            listing_id,
            vendor.id,
            data.model_copy(update={"organizer_id": None}),
        )
    except ListingNotFoundError as exc:
        raise VendorNotFoundError from exc
    except ListingOwnershipError as exc:
        raise VendorPermissionError(str(exc)) from exc


def list_vendor_bookings(db: Session, vendor_id: int) -> list[Booking]:
    statement = (
        select(Booking)
        .where(Booking.vendor_id == vendor_id)
        .order_by(Booking.created_at.desc(), Booking.id.desc())
    )
    return list(db.scalars(statement).all())


def update_vendor_booking(
    db: Session, vendor_id: int, booking_id: int, new_status: str
) -> Booking:
    booking = db.get(Booking, booking_id)
    if booking is None:
        raise BookingNotFoundError
    if booking.vendor_id != vendor_id:
        raise VendorPermissionError("This booking belongs to another vendor")
    if booking.status.value == "cancelled":
        raise CommerceConflictError("Cancelled bookings cannot be updated")

    if booking.vendor_status == "pending" and new_status in {"accepted", "declined"}:
        booking.vendor_status = new_status
        if new_status == "declined":
            booking.commission_status = "void"
    elif (
        booking.vendor_status == "accepted"
        and new_status == "completed"
        and booking.status.value == "confirmed"
    ):
        booking.vendor_status = "completed"
        booking.commission_status = "due"
    else:
        raise CommerceConflictError(
            f"Cannot change vendor request from {booking.vendor_status} to {new_status}"
        )

    db.commit()
    db.refresh(booking)
    return booking


def update_vendor_status(
    db: Session, vendor_id: int, new_status: str, reason: str | None
) -> VendorProfile:
    profile = db.scalar(
        select(VendorProfile).where(VendorProfile.user_id == vendor_id)
    )
    if profile is None:
        raise VendorNotFoundError
    profile.status = new_status
    profile.rejection_reason = reason.strip() if reason and new_status != "approved" else None
    db.commit()
    db.refresh(profile)
    return profile


def list_vendor_listings_for_review(db: Session) -> list[ServiceListing]:
    statement = (
        select(ServiceListing)
        .where(ServiceListing.vendor_id.is_not(None))
        .order_by(ServiceListing.created_at.desc())
    )
    return list(db.scalars(statement).all())


def review_vendor_listing(
    db: Session,
    listing_id: int,
    status: str,
    note: str | None,
) -> ServiceListing:
    listing = db.get(ServiceListing, listing_id)
    if listing is None or listing.vendor_id is None:
        raise VendorNotFoundError
    profile = get_vendor_profile(db, listing.vendor_id)
    if status == "approved" and profile.status != "approved":
        raise VendorPermissionError(
            "Approve the vendor account before approving its service"
        )
    listing.vendor_status = status
    listing.vendor_review_note = note.strip() if note and status == "rejected" else None
    listing.is_active = status == "approved"
    db.commit()
    db.refresh(listing)
    return listing


def list_vendor_commissions(db: Session) -> list[Booking]:
    statement = (
        select(Booking)
        .where(
            or_(
                Booking.vendor_id.is_not(None),
                Booking.customer_commission_amount > 0,
            )
        )
        .order_by(Booking.created_at.desc(), Booking.id.desc())
    )
    return list(db.scalars(statement).all())


def settle_commission(
    db: Session, booking_id: int, new_status: str
) -> Booking:
    booking = db.get(Booking, booking_id)
    if booking is None or booking.vendor_id is None:
        raise BookingNotFoundError
    if booking.vendor_status != "completed" or booking.commission_status != "due":
        raise CommerceConflictError(
            "Commission can be settled only after a vendor completes the service"
        )
    booking.commission_status = new_status
    db.commit()
    db.refresh(booking)
    return booking


