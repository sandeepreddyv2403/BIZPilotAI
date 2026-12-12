import React, { useCallback, useEffect, useRef, useState } from "react";
import {
    fetchWebNotifications,
    markAllWebNotificationsRead,
    markWebNotificationRead,
} from "../api/notificationApi";
import "./NotificationBell.css";

function relativeDate(value) {
    if (!value) return "";
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return "";
    return date.toLocaleString("en-IN", {
        day: "2-digit",
        month: "short",
        hour: "2-digit",
        minute: "2-digit",
    });
}

export default function NotificationBell({ onSelect, onViewAll }) {
    const [open, setOpen] = useState(false);
    const [items, setItems] = useState([]);
    const [unreadCount, setUnreadCount] = useState(0);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState("");
    const [busy, setBusy] = useState(false);
    const rootRef = useRef(null);

    const load = useCallback(async () => {
        setLoading(true);
        setError("");
        try {
            const result = await fetchWebNotifications();
            setItems(result.notifications);
            setUnreadCount(result.unreadCount);
        } catch (err) {
            setError(err.message || "Unable to load notifications");
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        load();
        const timer = window.setInterval(load, 30000);
        return () => window.clearInterval(timer);
    }, [load]);

    useEffect(() => {
        const close = event => {
            if (rootRef.current && !rootRef.current.contains(event.target)) {
                setOpen(false);
            }
        };
        const onKey = event => {
            if (event.key === "Escape") setOpen(false);
        };
        document.addEventListener("mousedown", close);
        document.addEventListener("keydown", onKey);
        return () => {
            document.removeEventListener("mousedown", close);
            document.removeEventListener("keydown", onKey);
        };
    }, []);

    async function selectNotification(item) {
        setBusy(true);
        try {
            if (!item.is_read) {
                await markWebNotificationRead(item.id);
                setItems(current =>
                    current.map(row =>
                        String(row.id) === String(item.id)
                            ? { ...row, is_read: true }
                            : row
                    )
                );
                setUnreadCount(count => Math.max(0, count - 1));
            }
            setOpen(false);
            if (onSelect) onSelect(item);
        } catch (err) {
            setError(err.message || "Unable to open notification");
        } finally {
            setBusy(false);
        }
    }

    async function markAllRead() {
        setBusy(true);
        setError("");
        try {
            await markAllWebNotificationsRead();
            setItems(current => current.map(item => ({ ...item, is_read: true })));
            setUnreadCount(0);
        } catch (err) {
            setError(err.message || "Unable to mark notifications as read");
        } finally {
            setBusy(false);
        }
    }

    return (
        <div className="bp-notification-root" ref={rootRef}>
            <button
                type="button"
                className={`bp-notification-trigger ${open ? "is-open" : ""}`}
                onClick={() => {
                    setOpen(value => !value);
                    if (!open) load();
                }}
                aria-label={`Notifications, ${unreadCount} unread`}
                aria-expanded={open}
                title="Notifications"
            >
                <svg
                    className="bp-bell-icon"
                    viewBox="0 0 24 24"
                    aria-hidden="true"
                    focusable="false"
                >
                    <path
                        d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="1.8"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                    />
                    <path
                        d="M10 21h4"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="1.8"
                        strokeLinecap="round"
                    />
                </svg>
                {unreadCount > 0 && (
                    <span className="bp-notification-count">
                        {unreadCount > 99 ? "99+" : unreadCount}
                    </span>
                )}
            </button>

            {open && (
                <section className="bp-notification-popover" aria-label="Notifications">
                    <div className="bp-notification-heading">
                        <div>
                            <strong>Notifications</strong>
                            <small>{unreadCount} unread</small>
                        </div>
                        <div className="bp-notification-heading-actions">
                            <button type="button" onClick={load} disabled={loading} title="Refresh">↻</button>
                            <button type="button" onClick={markAllRead} disabled={busy || unreadCount === 0}>Mark all read</button>
                        </div>
                    </div>
                    {error && <p className="bp-notification-error">{error}</p>}
                    {loading && items.length === 0 ? (
                        <div className="bp-notification-empty">Loading notifications…</div>
                    ) : items.length === 0 ? (
                        <div className="bp-notification-empty">You're all caught up.</div>
                    ) : (
                        <div className="bp-notification-list">
                            {items.map(item => (
                                <button
                                    type="button"
                                    key={item.id}
                                    className={`bp-notification-item ${item.is_read ? "is-read" : "is-unread"}`}
                                    onClick={() => selectNotification(item)}
                                    disabled={busy}
                                >
                                    <span className="bp-notification-dot" />
                                    <span className="bp-notification-copy">
                                        <strong>{item.title || "Business notification"}</strong>
                                        <span>{item.message || "Open to view details"}</span>
                                        <small>{relativeDate(item.created_at)}</small>
                                    </span>
                                </button>
                            ))}
                        </div>
                    )}
                    <button
                        type="button"
                        className="bp-notification-view-all"
                        onClick={() => {
                            setOpen(false);
                            if (onViewAll) onViewAll();
                        }}
                    >
                        View all notifications <span aria-hidden="true">→</span>
                    </button>
                </section>
            )}
        </div>
    );
}
