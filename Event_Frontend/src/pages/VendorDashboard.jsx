import { useCallback, useEffect, useRef, useState } from "react";
import { ClipboardList, LayoutDashboard, PackagePlus } from "lucide-react";
import { useNavigate, useParams } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../context/AuthContext";
import DashboardLayout from "../components/DashboardLayout";
import EventConversation from "../components/EventConversation";
import { formatINR } from "../utils/format";

const initialService = {
  title: "",
  description: "",
  category_id: "",
  price: "",
  price_unit: "per_event",
  dietary_type: "",
  image_url: "",
  event_category_ids: [],
};

function VendorDashboard() {
  const { user, token, logout } = useAuth();
  const navigate = useNavigate();
  const { section: sectionParam } = useParams();
  const [profile, setProfile] = useState(null);
  const [categories, setCategories] = useState([]);
  const [services, setServices] = useState([]);
  const [bookings, setBookings] = useState([]);
  const [commissionRates, setCommissionRates] = useState(null);
  const [serviceForm, setServiceForm] = useState(initialService);
  const [editingServiceId, setEditingServiceId] = useState(null);
  const [imageUploadStatus, setImageUploadStatus] = useState(null);
  const [imagePreviewError, setImagePreviewError] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [activeBookingId, setActiveBookingId] = useState(null);
  const workspaceRef = useRef(null);

  const sections = [
    { id: "overview", label: "Overview", icon: LayoutDashboard },
    { id: "services", label: "My services", icon: PackagePlus },
    { id: "bookings", label: "Service requests", icon: ClipboardList },
  ];
  const activeSection = sections.find((item) => item.id === sectionParam)?.id || "overview";
  const header = {
    overview: ["Vendor overview", "Track your application, service listings, and requests."],
    services: ["My services", "Submit services for admin review before they appear publicly."],
    bookings: ["Service requests", "Respond to customer bookings and coordinate delivery."],
  }[activeSection];
  const activeCategories = categories.filter((category) => category.is_active);
  const selectedCategory = activeCategories.find((category) => category.id === Number(serviceForm.category_id));
  const isCatering = selectedCategory?.name.trim().toLowerCase() === "catering";

  const refresh = useCallback(async () => {
    const [vendorProfile, serviceCategories, rates] = await Promise.all([
      api.vendorProfile(token),
      api.categories("?kind=service&limit=200"),
      api.commissionRates(),
    ]);
    setProfile(vendorProfile);
    setCategories(serviceCategories);
    setCommissionRates(rates);
    if (vendorProfile.status === "approved") {
      const [vendorServices, vendorBookings] = await Promise.all([
        api.vendorServices(token),
        api.vendorBookings(token),
      ]);
      setServices(vendorServices);
      setBookings(vendorBookings);
    } else {
      setServices([]);
      setBookings([]);
    }
    setError("");
  }, [token]);

  useEffect(() => {
    refresh().catch((requestError) => setError(requestError.message));
  }, [refresh]);

  useEffect(() => {
    if (workspaceRef.current) workspaceRef.current.scrollTop = 0;
  }, [activeSection]);

  useEffect(() => {
    if (sectionParam && !sections.some((item) => item.id === sectionParam.toLowerCase())) {
      navigate("/vendor/overview", { replace: true });
    }
  }, [navigate, sectionParam]);

  const runAction = async (action, successMessage) => {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await action();
      await refresh();
      setNotice(successMessage);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setBusy(false);
    }
  };

  const uploadServiceImage = async (event) => {
    const fileInput = event.currentTarget;
    const file = event.target.files?.[0];
    if (!file) return;

    setBusy(true);
    setError("");
    setNotice("");
    setImageUploadStatus({ kind: "pending", message: `Uploading ${file.name}…` });
    try {
      const uploaded = await api.uploadImage(token, file);
      setServiceForm((current) => ({ ...current, image_url: uploaded.image_url }));
      setImagePreviewError(false);
      setImageUploadStatus({
        kind: "success",
        message: `${file.name} uploaded. Submit the listing to save it.`,
      });
    } catch (requestError) {
      setImageUploadStatus({ kind: "error", message: requestError.message });
    } finally {
      setBusy(false);
      fileInput.value = "";
    }
  };

  const updateImageUrl = (image_url) => {
    setServiceForm((current) => ({ ...current, image_url }));
    setImagePreviewError(false);
    setImageUploadStatus(null);
  };

  const submitService = (event) => {
    event.preventDefault();
    runAction(async () => {
      const payload = {
        title: serviceForm.title.trim(),
        description: serviceForm.description.trim() || null,
        category_id: Number(serviceForm.category_id),
        organizer_id: null,
        event_category_ids: serviceForm.event_category_ids,
        price: Number(serviceForm.price),
        price_unit: serviceForm.price_unit,
        dietary_type: serviceForm.dietary_type || null,
        image_url: serviceForm.image_url.trim() || null,
      };
      if (editingServiceId) {
        await api.updateVendorService(token, editingServiceId, payload);
      } else {
        await api.createVendorService(token, payload);
      }
      setServiceForm(initialService);
      setEditingServiceId(null);
      setImageUploadStatus(null);
      setImagePreviewError(false);
    }, editingServiceId
      ? "Service updated and resubmitted for admin review."
      : "Service submitted. It will be visible after admin approval.");
  };

  const editService = (service) => {
    setEditingServiceId(service.id);
    setServiceForm({
      ...initialService,
      title: service.title,
      description: service.description || "",
      category_id: String(service.category_id),
      price: String(service.price),
      price_unit: service.price_unit,
      dietary_type: service.dietary_type || "",
      image_url: service.image_url || "",
      event_category_ids: service.event_category_ids || [],
    });
    setImageUploadStatus(null);
    setImagePreviewError(false);
    navigateTo("services");
  };

  const updateBooking = (booking, status) => runAction(
    () => api.updateVendorBooking(token, booking.id, status),
    `Booking #${booking.id} updated.`,
  );

  const navigateTo = (section) => navigate(`/vendor/${section}`);
  const exitVendor = () => {
    logout();
    navigate("/", { replace: true });
  };
  const stats = [
    { label: "Service listings", value: services.length },
    { label: "Customer requests", value: bookings.length },
    { label: "Commission rate", value: `${commissionRates?.vendor_rate ?? "—"}%`, detail: "Applied to new vendor bookings" },
  ];

  const renderBooking = (booking) => {
    const event = {
      id: booking.event_id,
      title: booking.event_title,
      customer_id: booking.customer_id,
      customer_name: booking.customer_name,
    };
    return (
      <article className="vendor-booking-card" key={booking.id}>
        <div className="vendor-booking-heading">
          <div>
            <p className="vendor-reference">BOOKING #{booking.id} · EVENT #{booking.event_id}</p>
            <h3>{booking.item_title}</h3>
            <p className="muted">{booking.customer_name} · {booking.event_title}</p>
          </div>
          <span className={`customer-status customer-status-${booking.vendor_status}`}>{booking.vendor_status.replaceAll("_", " ")}</span>
        </div>
        <div className="vendor-booking-facts">
          <p><strong>Booking subtotal</strong><span>{formatINR(booking.total_price)}</span></p>
          <p><strong>Customer fee (recorded)</strong><span>{formatINR(booking.customer_commission_amount)}</span></p>
          <p><strong>Platform commission ({booking.commission_rate}%)</strong><span>{formatINR(booking.commission_amount)}</span></p>
          <p><strong>Estimated vendor share</strong><span>{formatINR(Number(booking.total_price) - Number(booking.commission_amount))}</span></p>
          <p><strong>Event approval</strong><span>{booking.status}</span></p>
        </div>
        <div className="vendor-booking-actions">
          {booking.customer_phone && <a className="btn btn-small btn-outline" href={`tel:${booking.customer_phone}`}>Call customer</a>}
          <button className="btn btn-small btn-outline" type="button" onClick={() => setActiveBookingId((current) => current === booking.id ? null : booking.id)}>
            {activeBookingId === booking.id ? "Close chat" : "Message customer"}
          </button>
          {booking.vendor_status === "pending" && (
            <>
              <button className="btn btn-small" type="button" disabled={busy} onClick={() => updateBooking(booking, "accepted")}>Accept request</button>
              <button className="admin-action-button danger" type="button" disabled={busy} onClick={() => updateBooking(booking, "declined")}>Decline</button>
            </>
          )}
          {booking.vendor_status === "accepted" && booking.status === "confirmed" && (
            <button className="btn btn-small" type="button" disabled={busy} onClick={() => updateBooking(booking, "completed")}>Mark service complete</button>
          )}
        </div>
        {activeBookingId === booking.id && (
          <EventConversation event={event} bookings={[booking]} />
        )}
      </article>
    );
  };

  return (
    <DashboardLayout
      variant="vendor"
      user={user}
      roleLabel="Vendor"
      onLogout={exitVendor}
      eyebrow="JAGA EVENTS PARTNER WORKSPACE"
      title={header[0]}
      description={header[1]}
      navItems={sections.map((item) => ({
        ...item,
        count: item.id === "services" ? services.length : item.id === "bookings" ? bookings.length : undefined,
      }))}
      activeItem={activeSection}
      onNavigate={navigateTo}
      stats={activeSection === "overview" && profile?.status === "approved" ? stats : []}
      workspaceRef={workspaceRef}
    >
      {error && <p className="error admin-alert" role="alert">{error}</p>}
      {notice && <p className="ok-text admin-alert" role="status">{notice}</p>}
      {!profile && !error && <p role="status">Loading vendor workspace…</p>}
      {profile && profile.status !== "approved" && (
        <section className={`vendor-review-notice vendor-review-${profile.status}`}>
          <h2>{profile.status === "pending" ? "Application under review" : `Vendor account ${profile.status}`}</h2>
          <p>{profile.status === "pending"
            ? "An administrator needs to approve your business before you can publish services or receive bookings."
            : profile.rejection_reason || "Contact Jaga Events support if you think this is an error."}</p>
        </section>
      )}

      {profile?.status === "approved" && activeSection === "overview" && (
        <section className="admin-panel">
          <h2>Welcome, {profile.business_name}</h2>
          <p className="muted">Add a service for review, then manage customer requests from this workspace.</p>
          <p>Your current platform commission rate is <strong>{commissionRates?.vendor_rate ?? "…"}%</strong>. Each booking keeps its own rate snapshot.</p>
          <button className="btn btn-small" type="button" onClick={() => navigateTo("services")}>Add a service</button>
        </section>
      )}

      {profile?.status === "approved" && activeSection === "services" && (
        <>
          <section className="admin-panel">
            <h2>{editingServiceId ? "Update service" : "Submit a service"}</h2>
            <p className="muted">Every new listing stays hidden until an administrator approves it.</p>
            <form className="organizer-form" onSubmit={submitService}>
              <label>Service name<input value={serviceForm.title} onChange={(event) => setServiceForm({ ...serviceForm, title: event.target.value })} maxLength={150} required /></label>
              <label>Description<textarea value={serviceForm.description} onChange={(event) => setServiceForm({ ...serviceForm, description: event.target.value })} maxLength={5000} /></label>
              <div className="form-grid">
                <label>Category<select value={serviceForm.category_id} onChange={(event) => setServiceForm({ ...serviceForm, category_id: event.target.value, dietary_type: "" })} required>
                  <option value="">Choose category</option>
                  {activeCategories.map((category) => <option key={category.id} value={category.id}>{category.name}</option>)}
                </select></label>
                <label>Price (₹)<input type="number" min="0" step="0.01" value={serviceForm.price} onChange={(event) => setServiceForm({ ...serviceForm, price: event.target.value })} required /></label>
                <label>Price unit<select value={serviceForm.price_unit} onChange={(event) => setServiceForm({ ...serviceForm, price_unit: event.target.value })}>
                  <option value="per_event">Per event</option><option value="per_person">Per person</option><option value="per_plate">Per plate</option>
                </select></label>
                {isCatering && <label>Food type<select value={serviceForm.dietary_type} onChange={(event) => setServiceForm({ ...serviceForm, dietary_type: event.target.value })} required>
                  <option value="">Choose type</option><option value="veg">Vegetarian</option><option value="non_veg">Non-vegetarian</option>
                </select></label>}
                <label className="span2">Image URL (optional)
                  <input type="url" maxLength={2048} placeholder="https://example.com/image.jpg" value={serviceForm.image_url} onChange={(event) => updateImageUrl(event.target.value)} />
                  <small>Use a direct public image link, not an image-search or webpage link.</small>
                </label>
                <label className="span2">Or upload an image
                  <input type="file" accept="image/jpeg,image/png,image/gif,image/webp" disabled={busy} onChange={uploadServiceImage} />
                </label>
                {imageUploadStatus && (
                  <p className={`span2 image-upload-status ${imageUploadStatus.kind}`} role={imageUploadStatus.kind === "error" ? "alert" : "status"}>
                    {imageUploadStatus.message}
                  </p>
                )}
                {serviceForm.image_url && (
                  <div className="span2">
                    <img
                      className="catalog-image-preview"
                      src={serviceForm.image_url}
                      alt="Service image preview"
                      onError={() => setImagePreviewError(true)}
                    />
                    {imagePreviewError && (
                      <p className="image-upload-status error" role="alert">
                        This image link could not be loaded. Use a direct public image URL or upload the image file.
                      </p>
                    )}
                  </div>
                )}
              </div>
              <div className="vendor-booking-actions">
                <button className="btn" type="submit" disabled={busy || profile.status !== "approved"}>{busy ? "Submitting…" : editingServiceId ? "Resubmit for approval" : "Submit for approval"}</button>
                {editingServiceId && <button className="btn btn-outline" type="button" onClick={() => { setEditingServiceId(null); setServiceForm(initialService); }}>Cancel edit</button>}
              </div>
            </form>
          </section>
          <section className="admin-panel">
            <h2>Your submitted services</h2>
            {services.length ? <div className="vendor-service-list">{services.map((service) => (
              <article key={service.id}>
                <div><h3>{service.title}</h3><p className="muted">{formatINR(service.price)} · {service.price_unit.replaceAll("_", " ")}</p></div>
                <span className={`customer-status customer-status-${service.vendor_status}`}>{service.vendor_status}</span>
                {service.vendor_review_note && <p className="error">{service.vendor_review_note}</p>}
                <button className="admin-action-button" type="button" onClick={() => editService(service)}>
                  {service.vendor_status === "rejected" ? "Edit and resubmit" : "Edit service"}
                </button>
              </article>
            ))}</div> : <p className="empty-text">No services submitted yet.</p>}
          </section>
        </>
      )}

      {profile?.status === "approved" && activeSection === "bookings" && (
        <section className="admin-panel">
          <h2>Customer service requests</h2>
          {bookings.length ? <div className="vendor-booking-list">{bookings.map(renderBooking)}</div> : <p className="empty-text">No customer requests yet.</p>}
        </section>
      )}
    </DashboardLayout>
  );
}

export default VendorDashboard;
