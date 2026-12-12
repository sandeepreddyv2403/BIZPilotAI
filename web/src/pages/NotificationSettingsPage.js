import React, { useEffect, useState } from "react";
import {
    fetchWebNotificationPreferences,
    saveWebNotificationPreferences,
} from "../api/notificationPreferencesApi";
import "./NotificationSettingsPage.css";

const DEFAULT_PREFERENCES = {
    push_jobs: true,
    push_expenses: true,
    push_inventory: true,
    push_reminders: true,
    push_general: true,
};

const SETTINGS = [
    {
        key: "push_jobs",
        title: "Service job updates",
        description: "New jobs, assignments and important service job status updates.",
        icon: "⚙",
    },
    {
        key: "push_expenses",
        title: "Expense notifications",
        description: "Technician expense submissions and approval-related alerts.",
        icon: "₹",
    },
    {
        key: "push_inventory",
        title: "Inventory alerts",
        description: "Low-stock alerts, stock requests and inventory activity.",
        icon: "▤",
    },
    {
        key: "push_reminders",
        title: "Service reminders",
        description: "Upcoming customer service reminders and scheduled follow-ups.",
        icon: "◷",
    },
    {
        key: "push_general",
        title: "General notifications",
        description: "Other important business and workspace announcements.",
        icon: "✧",
    },
];

export default function NotificationSettingsPage() {
    const [preferences, setPreferences] = useState(DEFAULT_PREFERENCES);
    const [registeredDevices, setRegisteredDevices] = useState(0);
    const [loading, setLoading] = useState(true);
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState("");
    const [notice, setNotice] = useState("");

    useEffect(() => {
        let mounted = true;

        async function load() {
            setLoading(true);
            setError("");
            try {
                const result = await fetchWebNotificationPreferences();
                if (!mounted) return;
                const saved = result.preferences || {};
                setPreferences({
                    push_jobs: saved.push_jobs ?? true,
                    push_expenses: saved.push_expenses ?? true,
                    push_inventory: saved.push_inventory ?? true,
                    push_reminders: saved.push_reminders ?? true,
                    push_general: saved.push_general ?? true,
                });
                setRegisteredDevices(Number(result.registered_devices || 0));
            } catch (err) {
                if (mounted) setError(err.message || "Unable to load notification preferences.");
            } finally {
                if (mounted) setLoading(false);
            }
        }

        load();
        return () => { mounted = false; };
    }, []);

    function togglePreference(key) {
        setPreferences(current => ({ ...current, [key]: !current[key] }));
        setNotice("");
    }

    async function handleSave() {
        setSaving(true);
        setError("");
        setNotice("");
        try {
            const result = await saveWebNotificationPreferences(preferences);
            if (result.preferences) {
                setPreferences(current => ({ ...current, ...result.preferences }));
            }
            setNotice("Your notification preferences have been saved.");
        } catch (err) {
            setError(err.message || "Unable to save notification preferences.");
        } finally {
            setSaving(false);
        }
    }

    function enableAll() {
        setPreferences(Object.fromEntries(Object.keys(DEFAULT_PREFERENCES).map(key => [key, true])));
        setNotice("");
    }

    function disableAll() {
        setPreferences(Object.fromEntries(Object.keys(DEFAULT_PREFERENCES).map(key => [key, false])));
        setNotice("");
    }

    return (
        <section className="bp-notification-settings">
            <div className="bp-ns-heading">
                <div>
                    <span className="bp-ns-eyebrow">WORKSPACE / PREFERENCES</span>
                    <h2>Notification Settings</h2>
                    <p>Choose which business alerts should be sent to your registered push devices.</p>
                </div>
                <div className="bp-ns-device-count">
                    <span className="bp-ns-device-icon">▣</span>
                    <span><strong>{registeredDevices}</strong><small>Registered push devices</small></span>
                </div>
            </div>

            <div className="bp-ns-info">
                <span className="bp-ns-info-icon">i</span>
                <p>These preferences control push notifications. Your in-app notification history remains available in the Notification Center.</p>
            </div>

            <div className="bp-ns-panel">
                <div className="bp-ns-panel-heading">
                    <div>
                        <h3>Push notification categories</h3>
                        <p>Changes apply to your account across supported devices.</p>
                    </div>
                    <div className="bp-ns-bulk-actions">
                        <button type="button" onClick={enableAll} disabled={loading || saving}>Enable all</button>
                        <button type="button" onClick={disableAll} disabled={loading || saving}>Disable all</button>
                    </div>
                </div>

                {error && <div className="bp-ns-alert error">{error}</div>}
                {notice && <div className="bp-ns-alert success">{notice}</div>}

                {loading ? (
                    <div className="bp-ns-loading">Loading your notification preferences…</div>
                ) : (
                    <div className="bp-ns-options">
                        {SETTINGS.map(item => (
                            <div className="bp-ns-option" key={item.key}>
                                <div className="bp-ns-option-icon">{item.icon}</div>
                                <div className="bp-ns-option-copy">
                                    <strong>{item.title}</strong>
                                    <span>{item.description}</span>
                                </div>
                                <button
                                    type="button"
                                    role="switch"
                                    aria-checked={Boolean(preferences[item.key])}
                                    aria-label={`${item.title}: ${preferences[item.key] ? "On" : "Off"}`}
                                    className={`bp-ns-switch ${preferences[item.key] ? "on" : "off"}`}
                                    onClick={() => togglePreference(item.key)}
                                    disabled={saving}
                                >
                                    <span />
                                </button>
                            </div>
                        ))}
                    </div>
                )}

                <div className="bp-ns-footer">
                    <span>Remember to save your changes.</span>
                    <button type="button" onClick={handleSave} disabled={loading || saving}>
                        {saving ? "Saving…" : "Save preferences"}
                    </button>
                </div>
            </div>
        </section>
    );
}
