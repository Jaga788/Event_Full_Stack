import { useEffect, useMemo, useState } from "react";
import { X } from "lucide-react";
import { useOrders } from "../context/OrderContext";
import { useAuth } from "../context/AuthContext";
import EventConversation from "../components/EventConversation";
import { formatINR } from "../utils/format";

function formatDate(value) {
  return value
    ? new Date(value).toLocaleDateString(undefined, {
      year: "numeric",
      month: "long",
      day: "numeric",
    })
    : "Not scheduled";
}

function Orders() {
  const { orders, events, cancelOrder, error, loading } = useOrders();
  const { user } = useAuth();
  const [actionError, setActionError] = useState("");
  const [selectedEvent, setSelectedEvent] = useState(null);
  const bookingsByEvent = useMemo(() => {
    const grouped = new Map();
    orders.forEach((booking) => {
      const current = grouped.get(booking.event_id) || [];
      grouped.set(booking.event_id, [...current, booking]);
    });
    return grouped;
  }, [orders]);
  const selectedBookings = selectedEvent
    ? bookingsByEvent.get(selectedEvent.id) || []
    : [];

  useEffect(() => {
    if (!selectedEvent) return undefined;
    const closeOnEscape = (event) => {
      if (event.key === "Escape") setSelectedEvent(null);
    };
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [selectedEvent]);

  const handleCancel = async (bookingId) => {
    setActionError("");
    try {
      await cancelOrder(bookingId);
    } catch (cancelError) {
      setActionError(cancelError.message);
    }
  };

  if (loading) {
    return (
      <div className="customer-orders-page">
        <p className="eyebrow">YOUR JAGA EVENTS ACCOUNT</p>
        <h1>My Events & Bookings</h1>
        <p role="status">Loading your event requests…</p>
      </div>
    );
  }

  return (
    <div className="customer-orders-page">
      <header className="customer-orders-heading">
        <div>
          <p className="eyebrow">YOUR JAGA EVENTS ACCOUNT</p>
          <h1>My Events & Bookings</h1>
          <p className="muted">Track your event requests, service bookings, and organizer assignments.</p>
        </div>
        <span className="customer-order-count">
          {events.length} {events.length === 1 ? "event" : "events"}
        </span>
      </header>

      {error && <div className="error customer-orders-alert" role="alert">{error}</div>}
      {actionError && <div className="error customer-orders-alert" role="alert">{actionError}</div>}

      {!events.length && !orders.length ? (
        <div className="customer-orders-empty">
          <h2>No event requests yet</h2>
          <p>Plan an event or book a service to see its progress here.</p>
        </div>
      ) : (
        <div className="customer-event-grid">
          {events.map((event) => {
            const eventBookings = bookingsByEvent.get(event.id) || [];
            const subtotal = eventBookings.reduce(
              (sum, booking) => sum + Number(booking.total_price),
              0,
            );
            const customerFees = eventBookings.reduce(
              (sum, booking) => sum + Number(booking.customer_commission_amount),
              0,
            );
            return (
              <article className="customer-event-card" key={event.id}>
                <div className="customer-event-card-top">
                  <div>
                    <p className="customer-event-reference">EVENT REQUEST #{event.id}</p>
                    <h2>{event.title}</h2>
                    <p className="muted">Submitted {formatDate(event.created_at)}</p>
                  </div>
                  <span className={`customer-status customer-status-${event.status}`}>
                    {event.status}
                  </span>
                </div>
                <div className="customer-event-summary">
                  <p><strong>Event date</strong><span>{formatDate(event.event_date)}</span></p>
                  <p><strong>Venue</strong><span>{event.venue || "Not specified"}</span></p>
                  <p>
                    <strong>Event organizer</strong>
                    <span>{event.organizer_name || "Not assigned yet"}</span>
                  </p>
                  <p>
                    <strong>Service bookings</strong>
                    <span>{eventBookings.length}</span>
                  </p>
                </div>
                <div className="customer-event-card-bottom">
                  <span>
                    Booking estimate <strong>{formatINR(subtotal + customerFees)}</strong>
                  </span>
                  <button
                    className="btn btn-small"
                    type="button"
                    onClick={() => {
                      setActionError("");
                      setSelectedEvent(event);
                    }}
                  >
                    View details
                  </button>
                </div>
              </article>
            );
          })}
        </div>
      )}

      {selectedEvent && (
        <div
          className="customer-event-modal-backdrop"
          onMouseDown={(mouseEvent) => {
            if (mouseEvent.target === mouseEvent.currentTarget) setSelectedEvent(null);
          }}
        >
          <section
            className="customer-event-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="customer-event-modal-title"
          >
            <header className="customer-event-modal-header">
              <div>
                <p className="eyebrow">EVENT REQUEST #{selectedEvent.id}</p>
                <h2 id="customer-event-modal-title">{selectedEvent.title}</h2>
              </div>
              <button
                type="button"
                className="customer-modal-close"
                aria-label="Close event details"
                onClick={() => setSelectedEvent(null)}
              >
                <X size={20} aria-hidden="true" />
              </button>
            </header>

            <span className={`customer-status customer-status-${selectedEvent.status}`}>
              {selectedEvent.status}
            </span>
            <div className="customer-event-modal-facts">
              <p><strong>Event date</strong><span>{formatDate(selectedEvent.event_date)}</span></p>
              <p><strong>Venue</strong><span>{selectedEvent.venue || "Not specified"}</span></p>
              <p>
                <strong>Event organizer</strong>
                <span>{selectedEvent.organizer_name || "Not assigned yet"}</span>
              </p>
              <p>
                <strong>Budget</strong>
                <span>{selectedEvent.budget == null ? "Not specified" : formatINR(selectedEvent.budget)}</span>
              </p>
              {selectedEvent.description && (
                <p className="customer-event-description">
                  <strong>Event details</strong><span>{selectedEvent.description}</span>
                </p>
              )}
            </div>

            <section className="customer-bookings-section">
              <h3>Service bookings</h3>
              {selectedBookings.length ? selectedBookings.map((booking) => (
                <article className="customer-booking-card" key={booking.id}>
                  <div className="customer-booking-card-header">
                    <div>
                      <strong>{booking.item_title}</strong>
                      <span>Booking #{booking.id}</span>
                    </div>
                    <span className={`customer-status customer-status-${booking.status}`}>
                      {booking.status}
                    </span>
                  </div>
                  <p>
                    {booking.quantity} × {formatINR(booking.unit_price)}
                    {" · Subtotal: "}{formatINR(booking.total_price)}
                    {" · Customer fee: "}{formatINR(booking.customer_commission_amount)}
                    {" · Estimate: "}{formatINR(Number(booking.total_price) + Number(booking.customer_commission_amount))}
                  </p>
                  <p className="muted">Customer fee ({booking.customer_commission_rate}%) is recorded with the request; payment is handled separately.</p>
                  <p>
                    <strong>Service organizer:</strong>{" "}
                    {booking.organizer_name || "Not assigned yet"}
                  </p>
                  {booking.vendor_name && (
                    <div className="customer-vendor-contact">
                      <p><strong>Service vendor:</strong> {booking.vendor_name}</p>
                      <span className={`customer-status customer-status-${booking.vendor_status}`}>
                        Vendor {booking.vendor_status}
                      </span>
                      {booking.vendor_phone && (
                        <a className="btn btn-small btn-outline" href={`tel:${booking.vendor_phone}`}>
                          Call vendor
                        </a>
                      )}
                    </div>
                  )}
                  {booking.status === "requested" && user?.role === "customer" && (
                    <button
                      className="btn btn-small btn-outline"
                      type="button"
                      onClick={() => handleCancel(booking.id)}
                    >
                      Cancel booking
                    </button>
                  )}
                </article>
              )) : (
                <p className="muted">No separate service bookings for this event.</p>
              )}
            </section>

            {user?.role === "customer" && (
              <EventConversation event={selectedEvent} bookings={selectedBookings} />
            )}
            <button
              className="btn btn-small customer-event-modal-close-action"
              type="button"
              onClick={() => setSelectedEvent(null)}
            >
              Close details
            </button>
          </section>
        </div>
      )}
    </div>
  );
}

export default Orders;
