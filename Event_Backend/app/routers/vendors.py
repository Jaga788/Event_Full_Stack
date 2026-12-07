from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.roles import UserRole
from app.core.security import require_roles
from app.database import get_db
from app.models.user import User
from app.models.vendor_profile import VendorProfile
from app.schemas.commerce import BookingRead
from app.schemas.service_listing import ServiceListingCreate, ServiceListingRead
from app.schemas.vendor import (
    CommissionRatesRead,
    CommissionRatesUpdate,
    CommissionStatusUpdate,
    VendorBookingStatusUpdate,
    VendorListingReview,
    VendorProfileRead,
    VendorRegister,
    VendorStatusUpdate,
)
from app.services import vendor_marketplace_service as vendor_service
from app.services import commission_service
from app.services.commerce_service import BookingNotFoundError, CommerceConflictError
from app.services.service_listing_service import ListingReferenceError
from app.services.vendor_marketplace_service import (
    VendorAlreadyExistsError,
    VendorNotFoundError,
    VendorPermissionError,
)

router = APIRouter(prefix="/vendors", tags=["vendors"])


def _read_vendor_profile(
    db: Session, profile: VendorProfile
) -> VendorProfileRead:
    vendor_profile = VendorProfileRead.model_validate(profile)
    current_rates = commission_service.get_commission_settings(db)
    return vendor_profile.model_copy(
        update={"commission_percent": current_rates.vendor_rate}
    )


@router.get("/commission-rates", response_model=CommissionRatesRead)
def get_commission_rates(
    db: Session = Depends(get_db),
) -> CommissionRatesRead:
    return commission_service.get_commission_settings(db)


@router.post(
    "/register",
    response_model=VendorProfileRead,
    status_code=status.HTTP_201_CREATED,
)
def register_vendor(
    data: VendorRegister, db: Session = Depends(get_db)
) -> VendorProfileRead:
    try:
        profile = vendor_service.register_vendor(db, data)
        return _read_vendor_profile(db, profile)
    except VendorAlreadyExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        ) from exc


@router.get("/me", response_model=VendorProfileRead)
def get_my_vendor_profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.VENDOR)),
) -> VendorProfileRead:
    try:
        profile = vendor_service.get_vendor_profile(db, current_user.id)
        return _read_vendor_profile(db, profile)
    except VendorNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vendor profile not found",
        ) from exc


@router.get("/services", response_model=list[ServiceListingRead])
def get_my_vendor_services(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.VENDOR)),
) -> list[ServiceListingRead]:
    return vendor_service.list_vendor_services(db, current_user.id)


@router.post(
    "/services",
    response_model=ServiceListingRead,
    status_code=status.HTTP_201_CREATED,
)
def create_vendor_service(
    data: ServiceListingCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.VENDOR)),
) -> ServiceListingRead:
    try:
        return vendor_service.create_vendor_service(db, current_user, data)
    except VendorPermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)
        ) from exc
    except (ListingReferenceError, VendorNotFoundError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc


@router.put(
    "/services/{listing_id}",
    response_model=ServiceListingRead,
)
def update_vendor_service(
    listing_id: int,
    data: ServiceListingCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.VENDOR)),
) -> ServiceListingRead:
    try:
        return vendor_service.update_vendor_service(
            db, current_user, listing_id, data
        )
    except VendorNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vendor service not found",
        ) from exc
    except VendorPermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)
        ) from exc
    except ListingReferenceError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc


@router.get("/bookings", response_model=list[BookingRead])
def get_my_vendor_bookings(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.VENDOR)),
) -> list[BookingRead]:
    return vendor_service.list_vendor_bookings(db, current_user.id)


@router.patch("/bookings/{booking_id}/status", response_model=BookingRead)
def update_my_vendor_booking(
    booking_id: int,
    data: VendorBookingStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.VENDOR)),
) -> BookingRead:
    try:
        return vendor_service.update_vendor_booking(
            db, current_user.id, booking_id, data.status
        )
    except BookingNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found"
        ) from exc
    except VendorPermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)
        ) from exc
    except CommerceConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(exc)
        ) from exc


@router.get("", response_model=list[VendorProfileRead])
def list_vendors(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
) -> list[VendorProfileRead]:
    return vendor_service.list_vendor_profiles(db)


@router.patch(
    "/moderation/commission-rates",
    response_model=CommissionRatesRead,
)
def update_commission_rates(
    data: CommissionRatesUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(UserRole.ADMIN)),
) -> CommissionRatesRead:
    return commission_service.update_commission_settings(
        db,
        customer_rate=data.customer_rate,
        vendor_rate=data.vendor_rate,
        admin=admin,
    )


@router.patch("/{vendor_id}/status", response_model=VendorProfileRead)
def review_vendor(
    vendor_id: int,
    data: VendorStatusUpdate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
) -> VendorProfileRead:
    try:
        return vendor_service.update_vendor_status(
            db, vendor_id, data.status, data.rejection_reason
        )
    except VendorNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vendor profile not found",
        ) from exc


@router.get("/moderation/services", response_model=list[ServiceListingRead])
def get_vendor_services_for_review(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
) -> list[ServiceListingRead]:
    return vendor_service.list_vendor_listings_for_review(db)


@router.patch(
    "/moderation/services/{listing_id}",
    response_model=ServiceListingRead,
)
def review_vendor_service(
    listing_id: int,
    data: VendorListingReview,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
) -> ServiceListingRead:
    try:
        return vendor_service.review_vendor_listing(
            db, listing_id, data.status, data.rejection_reason
        )
    except VendorNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vendor service not found",
        ) from exc
    except VendorPermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(exc)
        ) from exc


@router.get("/moderation/commissions", response_model=list[BookingRead])
def get_vendor_commissions(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
) -> list[BookingRead]:
    return vendor_service.list_vendor_commissions(db)


@router.patch(
    "/moderation/bookings/{booking_id}/commission",
    response_model=BookingRead,
)
def settle_vendor_commission(
    booking_id: int,
    data: CommissionStatusUpdate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
) -> BookingRead:
    try:
        return vendor_service.settle_commission(
            db, booking_id, data.status
        )
    except BookingNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found"
        ) from exc
    except CommerceConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(exc)
        ) from exc
