from collections.abc import Iterator
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.database as database
from app.core.config import settings
from app.core.roles import UserRole
from app.main import app
from app.models.user import User


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    test_session_local = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
    )
    monkeypatch.setattr(database, "engine", engine)
    monkeypatch.setattr(database, "SessionLocal", test_session_local)
    monkeypatch.setattr(
        settings,
        "JWT_SECRET_KEY",
        SecretStr("test-jwt-secret-key-that-is-at-least-32-bytes"),
    )
    monkeypatch.setattr(settings, "VENDOR_COMMISSION_PERCENT", Decimal("12.5"))

    with TestClient(app) as test_client:
        yield test_client

    engine.dispose()


def register_user(client: TestClient, email: str) -> int:
    response = client.post(
        "/users",
        json={
            "full_name": email.split("@")[0],
            "email": email,
            "password": "safe-password-123",
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def login_headers(client: TestClient, email: str) -> dict[str, str]:
    response = client.post(
        "/auth/token",
        data={"username": email, "password": "safe-password-123"},
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def set_role(user_id: int, role: UserRole) -> None:
    with database.SessionLocal() as db:
        user = db.get(User, user_id)
        assert user is not None
        user.role = role
        db.commit()


def test_vendor_marketplace_booking_commission_and_chat(
    client: TestClient,
) -> None:
    vendor_registration = client.post(
        "/vendors/register",
        json={
            "full_name": "Asha Rao",
            "email": "asha-vendor@example.com",
            "password": "safe-password-123",
            "business_name": "Asha Catering",
            "description": "Fresh vegetarian catering",
            "phone": "+91 9876543210",
        },
    )
    assert vendor_registration.status_code == 201, vendor_registration.text
    vendor_profile = vendor_registration.json()
    vendor_id = vendor_profile["user_id"]
    assert vendor_profile["status"] == "pending"
    assert vendor_profile["role"] == "vendor"
    assert vendor_profile["commission_percent"] == "12.50"

    vendor_headers = login_headers(client, "asha-vendor@example.com")
    assert client.get("/vendors/me", headers=vendor_headers).json()["status"] == "pending"
    service_categories = client.get("/categories?kind=service").json()
    catering = next(item for item in service_categories if item["name"] == "Catering")
    service_data = {
        "title": "Vegetarian wedding catering",
        "description": "Seasonal South Indian menu",
        "category_id": catering["id"],
        "price": "800.00",
        "price_unit": "per_plate",
        "dietary_type": "veg",
        "image_url": "https://images.example.com/catering.png",
    }
    assert client.post(
        "/vendors/services", json=service_data, headers=vendor_headers
    ).status_code == 403

    admin_id = register_user(client, "marketplace-admin@example.com")
    set_role(admin_id, UserRole.ADMIN)
    admin_headers = login_headers(client, "marketplace-admin@example.com")
    initial_rates = client.get("/vendors/commission-rates")
    assert initial_rates.status_code == 200
    assert initial_rates.json()["customer_rate"] == "0.00"
    assert initial_rates.json()["vendor_rate"] == "12.50"
    assert client.patch(
        "/vendors/moderation/commission-rates",
        json={"customer_rate": 2.5, "vendor_rate": 12.5},
        headers=vendor_headers,
    ).status_code == 403
    changed_rates = client.patch(
        "/vendors/moderation/commission-rates",
        json={"customer_rate": 2.5, "vendor_rate": 12.5},
        headers=admin_headers,
    )
    assert changed_rates.status_code == 200, changed_rates.text
    assert changed_rates.json()["customer_rate"] == "2.50"
    assert changed_rates.json()["vendor_rate"] == "12.50"
    assert client.patch(
        "/vendors/moderation/commission-rates",
        json={"customer_rate": 100.01, "vendor_rate": 12.5},
        headers=admin_headers,
    ).status_code == 422

    vendor_approval = client.patch(
        f"/vendors/{vendor_id}/status",
        json={"status": "approved"},
        headers=admin_headers,
    )
    assert vendor_approval.status_code == 200

    submitted = client.post(
        "/vendors/services", json=service_data, headers=vendor_headers
    )
    assert submitted.status_code == 201, submitted.text
    listing = submitted.json()
    assert listing["vendor_id"] == vendor_id
    assert listing["vendor_status"] == "pending"
    assert listing["is_active"] is False
    assert listing["image_url"] == service_data["image_url"]
    assert listing["title"] not in {
        service["title"] for service in client.get("/services").json()
    }

    rejected = client.patch(
        f"/vendors/moderation/services/{listing['id']}",
        json={
            "status": "rejected",
            "rejection_reason": "Add more detail about the menu.",
        },
        headers=admin_headers,
    )
    assert rejected.status_code == 200
    assert rejected.json()["is_active"] is False
    assert rejected.json()["vendor_review_note"] == "Add more detail about the menu."
    updated_data = {**service_data, "price": "850.00"}
    resubmitted = client.put(
        f"/vendors/services/{listing['id']}",
        json=updated_data,
        headers=vendor_headers,
    )
    assert resubmitted.status_code == 200, resubmitted.text
    assert resubmitted.json()["vendor_status"] == "pending"
    assert resubmitted.json()["price"] == "850.00"
    assert resubmitted.json()["vendor_review_note"] is None

    approved_listing = client.patch(
        f"/vendors/moderation/services/{listing['id']}",
        json={"status": "approved"},
        headers=admin_headers,
    )
    assert approved_listing.status_code == 200, approved_listing.text
    public_listing = client.get(f"/services/{listing['id']}")
    assert public_listing.status_code == 200
    assert public_listing.json()["vendor_name"] == "Asha Catering"

    customer_id = register_user(client, "marketplace-customer@example.com")
    customer_headers = login_headers(client, "marketplace-customer@example.com")
    wedding = next(
        item
        for item in client.get("/categories?kind=event").json()
        if item["name"] == "Wedding"
    )
    event = client.post(
        "/events",
        json={
            "title": "Rao Wedding",
            "category_id": wedding["id"],
            "customer_phone": "9876501234",
            "event_date": "2027-12-05T10:00:00Z",
            "venue": "Garden Hall",
        },
        headers=customer_headers,
    )
    assert event.status_code == 201
    cart = client.post(
        "/cart/items",
        json={"service_listing_id": listing["id"], "quantity": 2},
        headers=customer_headers,
    )
    assert cart.status_code == 201, cart.text
    checkout = client.post(
        "/bookings/checkout",
        json={"event_id": event.json()["id"]},
        headers=customer_headers,
    )
    assert checkout.status_code == 201, checkout.text
    booking = checkout.json()[0]
    booking_id = booking["id"]
    assert booking["vendor_id"] == vendor_id
    assert booking["vendor_name"] == "Asha Catering"
    assert booking["vendor_phone"] == "+91 9876543210"
    assert booking["customer_phone"] == "9876501234"
    assert booking["vendor_status"] == "pending"
    assert booking["commission_rate"] == "12.50"
    assert booking["commission_amount"] == "212.50"
    assert booking["customer_commission_rate"] == "2.50"
    assert booking["customer_commission_amount"] == "42.50"
    assert booking["event_title"] == "Rao Wedding"
    assert booking["event_venue"] == "Garden Hall"
    assert booking["customer_email"] == "marketplace-customer@example.com"
    commission_ledger = client.get(
        "/vendors/moderation/commissions", headers=admin_headers
    )
    assert commission_ledger.status_code == 200
    ledger_booking = next(
        item for item in commission_ledger.json() if item["id"] == booking_id
    )
    assert ledger_booking["event_date"].startswith("2027-12-05T10:00:00")
    assert ledger_booking["customer_commission_amount"] == "42.50"

    updated_rates = client.patch(
        "/vendors/moderation/commission-rates",
        json={"customer_rate": 5, "vendor_rate": 20},
        headers=admin_headers,
    )
    assert updated_rates.status_code == 200
    refreshed_vendor_profile = client.get("/vendors/me", headers=vendor_headers)
    assert refreshed_vendor_profile.status_code == 200
    assert refreshed_vendor_profile.json()["commission_percent"] == "20.00"
    saved_booking = client.get(
        f"/bookings/{booking_id}", headers=customer_headers
    )
    assert saved_booking.status_code == 200
    assert saved_booking.json()["customer_commission_rate"] == "2.50"
    assert saved_booking.json()["customer_commission_amount"] == "42.50"
    assert saved_booking.json()["commission_rate"] == "12.50"
    other_vendor = client.post(
        "/vendors/register",
        json={
            "full_name": "Other Vendor",
            "email": "other-booking-vendor@example.com",
            "password": "safe-password-123",
            "business_name": "Other Business",
            "phone": "9876500000",
        },
    )
    assert other_vendor.status_code == 201
    other_vendor_headers = login_headers(client, "other-booking-vendor@example.com")
    assert client.get(
        f"/bookings/{booking_id}", headers=other_vendor_headers
    ).status_code == 403
    message_path = f"/events/{event.json()['id']}/messages"
    assert client.get(
        message_path,
        headers=other_vendor_headers,
    ).status_code == 403

    vendor_bookings = client.get("/vendors/bookings", headers=vendor_headers)
    assert vendor_bookings.status_code == 200
    assert [item["id"] for item in vendor_bookings.json()] == [booking_id]

    sent = client.post(
        message_path,
        json={"content": "Please confirm your event time.", "recipient_id": vendor_id},
        headers=customer_headers,
    )
    assert sent.status_code == 201, sent.text
    assert sent.json()["recipient_id"] == vendor_id
    reply = client.post(
        message_path,
        json={"content": "I will be ready to serve."},
        headers=vendor_headers,
    )
    assert reply.status_code == 201, reply.text
    assert reply.json()["recipient_id"] == customer_id

    event_accepted = client.patch(
        f"/events/{event.json()['id']}/status",
        json={"status": "confirmed"},
        headers=admin_headers,
    )
    assert event_accepted.status_code == 200
    vendor_accepted = client.patch(
        f"/vendors/bookings/{booking_id}/status",
        json={"status": "accepted"},
        headers=vendor_headers,
    )
    assert vendor_accepted.status_code == 200
    completed = client.patch(
        f"/vendors/bookings/{booking_id}/status",
        json={"status": "completed"},
        headers=vendor_headers,
    )
    assert completed.status_code == 200
    assert completed.json()["commission_status"] == "due"

    settled = client.patch(
        f"/vendors/moderation/bookings/{booking_id}/commission",
        json={"status": "settled"},
        headers=admin_headers,
    )
    assert settled.status_code == 200
    assert settled.json()["commission_status"] == "settled"


def test_vendor_resources_are_scoped_to_the_owner(client: TestClient) -> None:
    first = client.post(
        "/vendors/register",
        json={
            "full_name": "First Vendor",
            "email": "first-vendor@example.com",
            "password": "safe-password-123",
            "business_name": "First Business",
            "phone": "9876543210",
        },
    )
    second = client.post(
        "/vendors/register",
        json={
            "full_name": "Second Vendor",
            "email": "second-vendor@example.com",
            "password": "safe-password-123",
            "business_name": "Second Business",
            "phone": "9876543211",
        },
    )
    assert first.status_code == second.status_code == 201
    first_headers = login_headers(client, "first-vendor@example.com")
    second_headers = login_headers(client, "second-vendor@example.com")

    assert client.get("/bookings", headers=first_headers).json() == []
    assert client.get("/vendors/bookings", headers=second_headers).json() == []
    assert client.post(
        "/vendors/register",
        json={
            "full_name": "Duplicate Vendor",
            "email": "first-vendor@example.com",
            "password": "safe-password-123",
            "business_name": "Duplicate Business",
            "phone": "9876543212",
        },
    ).status_code == 409
