import React, { useCallback, useEffect, useState } from "react";
import {
    fetchWebNotificationPage,
    markAllWebNotificationsRead,
    markWebNotificationRead,
} from "../api/notificationApi";
import "./NotificationCenterPage.css";

const FILTERS = [
    { id: "all", label: "All notifications" },
    { id: "unread", label: "Unread" },
    { id: "read", label: "Read" },
];

function formatDate(value) {
    if (!value) return "—";
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? "—" : date.toLocaleString("en-IN", {
        day: "2-digit", month: "short", year: "numeric",
        hour: "2-digit", minute: "2-digit",
    });
}

function categoryLabel(item) {
    const metadata = typeof item.metadata === "string"
        ? (() => { try { return JSON.parse(item.metadata); } catch { return {}; } })()
        : (item.metadata || {});
    const value = item.category || metadata.category || item.entity_type || "general";
    return String(value).replace(/[_-]+/g, " ").replace(/\b\w/g, c => c.toUpperCase());
}

export default function NotificationCenterPage({ onBack, onSelect }) {
    const [status, setStatus] = useState("all");
    const [search, setSearch] = useState("");
    const [page, setPage] = useState(1);
    const [items, setItems] = useState([]);
    const [pagination, setPagination] = useState({ page: 1, pages: 1, total: 0 });
    const [unreadCount, setUnreadCount] = useState(0);
    const [loading, setLoading] = useState(true);
    const [busyId, setBusyId] = useState(null);
    const [error, setError] = useState("");

    const load = useCallback(async () => {
        setLoading(true);
        setError("");
        try {
            const result = await fetchWebNotificationPage({
                status, page, perPage: 20, search,
            });
            setItems(result.notifications);
            setPagination(result.pagination || { page, pages: 1, total: result.notifications.length });
            setUnreadCount(result.unreadCount);
        } catch (err) {
            setError(err.message || "Unable to load notifications");
        } finally {
            setLoading(false);
        }
    }, [status, page, search]);

    useEffect(() => { load(); }, [load]);

    async function openNotification(item) {
        setBusyId(item.id);
        setError("");
        try {
            if (!item.is_read) {
                await markWebNotificationRead(item.id);
                setItems(current => current.map(row =>
                    String(row.id) === String(item.id) ? { ...row, is_read: true } : row
                ));
                setUnreadCount(value => Math.max(0, value - 1));
            }
            if (onSelect) onSelect(item);
        } catch (err) {
            setError(err.message || "Unable to open notification");
        } finally {
            setBusyId(null);
        }
    }

    async function markAllRead() {
        try {
            await markAllWebNotificationsRead();
            setItems(current => current.map(item => ({ ...item, is_read: true })));
            setUnreadCount(0);
            if (status === "unread") load();
        } catch (err) {
            setError(err.message || "Unable to mark all as read");
        }
    }

    const pages = Math.max(1, Number(pagination.pages || 1));
    const total = Number(pagination.total ?? items.length);

    return (
        <section className="bp-center-page">
            <div className="bp-center-heading">
                <div>
                    <span className="bp-center-eyebrow">WORKSPACE / ACTIVITY</span>
                    <h2>Notification Center</h2>
                    <p>Review business updates, reminders and important activity.</p>
                </div>
                <div className="bp-center-heading-actions">
                    <button type="button" className="bp-center-secondary" onClick={load} disabled={loading}>Refresh</button>
                    <button type="button" className="bp-center-primary" onClick={markAllRead} disabled={unreadCount === 0}>Mark all as read</button>
                    {onBack && <button type="button" className="bp-center-back" onClick={onBack}>Back to workspace</button>}
                </div>
            </div>

            <div className="bp-center-summary">
                <div><span>Total matching notifications</span><strong>{total}</strong></div>
                <div><span>Unread notifications</span><strong>{unreadCount}</strong></div>
            </div>

            <section className="bp-center-panel">
                <div className="bp-center-toolbar">
                    <div className="bp-center-filters">
                        {FILTERS.map(filter => (
                            <button key={filter.id} type="button"
                                className={status === filter.id ? "active" : ""}
                                onClick={() => { setStatus(filter.id); setPage(1); }}>
                                {filter.label}
                            </button>
                        ))}
                    </div>
                    <input
                        type="search"
                        value={search}
                        placeholder="Search notification title or message…"
                        onChange={event => { setSearch(event.target.value); setPage(1); }}
                    />
                </div>

                {error && <div className="bp-center-error">{error}</div>}
                {loading ? <div className="bp-center-empty">Loading notifications…</div> :
                    items.length === 0 ? <div className="bp-center-empty">No notifications found for this filter.</div> :
                    <div className="bp-center-list">
                        {items.map(item => (
                            <button key={item.id} type="button"
                                className={`bp-center-item ${item.is_read ? "read" : "unread"}`}
                                onClick={() => openNotification(item)}
                                disabled={busyId !== null}>
                                <span className="bp-center-status-dot" />
                                <span className="bp-center-item-content">
                                    <span className="bp-center-item-top">
                                        <strong>{item.title || "Business notification"}</strong>
                                        <span className={`bp-center-read-label ${item.is_read ? "read" : "unread"}`}>
                                            {item.is_read ? "Read" : "Unread"}
                                        </span>
                                    </span>
                                    <span className="bp-center-message">{item.message || "Open to view details."}</span>
                                    <span className="bp-center-meta">
                                        <span>{categoryLabel(item)}</span>
                                        <span>{formatDate(item.created_at)}</span>
                                    </span>
                                </span>
                            </button>
                        ))}
                    </div>
                }

                <div className="bp-center-pagination">
                    <span>Page {page} of {pages}</span>
                    <div>
                        <button type="button" onClick={() => setPage(value => Math.max(1, value - 1))} disabled={page <= 1 || loading}>Previous</button>
                        <button type="button" onClick={() => setPage(value => Math.min(pages, value + 1))} disabled={page >= pages || loading}>Next</button>
                    </div>
                </div>
            </section>
        </section>
    );
}
