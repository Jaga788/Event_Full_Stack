import { useEffect, useMemo, useState } from "react";
import { api } from "../api";
import { useAuth } from "../context/AuthContext";

function EventConversation({ event, bookings = [], id }) {
  const { token, user } = useAuth();
  const [messages, setMessages] = useState([]);
  const [recipientId, setRecipientId] = useState("");
  const [content, setContent] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const recipients = useMemo(() => {
    if (user.role === "organizer") {
      return [{ id: event.customer_id, label: event.customer_name }];
    }
    if (user.role === "vendor") {
      return [{ id: event.customer_id, label: event.customer_name }];
    }
    if (user.role === "customer") {
      const assignedOrganizers = [
        ...(event.organizer_id
          ? [{ id: event.organizer_id, name: event.organizer_name }]
          : []),
        ...bookings
          .filter((booking) => booking.organizer_id)
          .map((booking) => ({
            id: booking.organizer_id,
            name: booking.organizer_name,
          })),
        ...bookings
          .filter((booking) => booking.vendor_id && booking.vendor_name)
          .map((booking) => ({
            id: booking.vendor_id,
            name: booking.vendor_name,
          })),
      ];
      return [...new Map(
        assignedOrganizers.map((organizer) => [
          organizer.id,
          { id: organizer.id, label: organizer.name || `Organizer #${organizer.id}` },
        ]),
      ).values()];
    }
    return [];
  }, [bookings, event, user.role]);

  useEffect(() => {
    const defaultRecipient = recipients[0]?.id;
    setRecipientId((current) =>
      recipients.some((recipient) => String(recipient.id) === current)
        ? current
        : defaultRecipient ? String(defaultRecipient) : "",
    );
  }, [recipients]);

  useEffect(() => {
    let active = true;
    let timeoutId;
    const refreshMessages = async () => {
      if (!active || document.visibilityState !== "visible") return;
      try {
        const result = await api.eventMessages(token, event.id);
        if (active) {
          setMessages((current) => {
            const messagesById = new Map(current.map((message) => [message.id, message]));
            result.forEach((message) => messagesById.set(message.id, message));
            return [...messagesById.values()].sort((left, right) => left.id - right.id);
          });
          setError("");
        }
      } catch (requestError) {
        if (active) setError(requestError.message);
        if ([401, 403, 404].includes(requestError.status)) return;
      }

      if (active) timeoutId = window.setTimeout(refreshMessages, 10000);
    };

    const handleVisibilityChange = () => {
      window.clearTimeout(timeoutId);
      if (document.visibilityState === "visible") refreshMessages();
    };

    document.addEventListener("visibilitychange", handleVisibilityChange);
    refreshMessages();
    return () => {
      active = false;
      document.removeEventListener("visibilitychange", handleVisibilityChange);
      window.clearTimeout(timeoutId);
    };
  }, [event.id, token]);

  const send = async (formEvent) => {
    formEvent.preventDefault();
    setBusy(true);
    setError("");
    try {
      const message = await api.sendEventMessage(token, event.id, {
        content: content.trim(),
        ...(recipientId ? { recipient_id: Number(recipientId) } : {}),
      });
      setMessages((current) => [...current, message]);
      setContent("");
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="event-conversation" id={id} aria-label="Event messages">
      <h3>Messages</h3>
      <div className="conversation-messages" role="log" aria-live="polite">
        {messages.map((message) => (
          <article
            className={message.sender_id === user.id ? "conversation-message mine" : "conversation-message"}
            key={message.id}
          >
            <p>{message.content}</p>
            <small>{message.sender_name} · {new Date(message.created_at).toLocaleString()}</small>
          </article>
        ))}
        {!messages.length && <p className="empty-text">No messages yet.</p>}
      </div>
      {recipients.length ? (
        <form className="conversation-form" onSubmit={send}>
          {recipients.length > 1 && (
            <label>
              Send to
              <select value={recipientId} onChange={(event) => setRecipientId(event.target.value)} required>
                {recipients.map((recipient) => (
                  <option key={recipient.id} value={recipient.id}>{recipient.label}</option>
                ))}
              </select>
            </label>
          )}
          <label>
            Message
            <textarea value={content} maxLength={5000} onChange={(event) => setContent(event.target.value)} required />
          </label>
          <button className="btn btn-small" type="submit" disabled={busy || !content.trim()}>
            {busy ? "Sending…" : "Send message"}
          </button>
        </form>
      ) : (
        <p className="muted">Messaging will be available after an organizer or vendor is assigned.</p>
      )}
      {error && <p className="error" role="alert">{error}</p>}
    </section>
  );
}

export default EventConversation;
