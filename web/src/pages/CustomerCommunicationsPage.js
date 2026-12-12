
import React, { useCallback, useEffect, useMemo, useState } from "react";

import {
    fetchCommunications,
    fetchCommunication,
    retryCommunication,
    fetchCommunicationTemplates,
    createCommunicationTemplate,
    updateCommunicationTemplate,
} from "../api/customerCommunicationApi";

import "./CustomerCommunicationsPage.css";

const EMPTY_TEMPLATE = {
    name: "",
    event_type: "service_job.created",
    channel: "email",
    language: "en",
    subject_template: "",
    body_template: "",
    is_active: true,
};

function getRows(result, keys = []) {
    const data = result?.data ?? result;

    if (Array.isArray(data)) return data;

    for (const key of keys) {
        if (Array.isArray(data?.[key])) return data[key];
    }

    return [];
}

function getError(error) {
    return error?.message || "Something went wrong. Please try again.";
}

function formatDate(value) {
    if (!value) return "—";

    const date = new Date(value);

    return Number.isNaN(date.getTime())
        ? "—"
        : date.toLocaleString();
}

function StatusBadge({ status }) {
    const value = (status || "unknown").toLowerCase();

    return (
        <span className={`cc-status cc-status-${value}`}>
            {value.replaceAll("_", " ")}
        </span>
    );
}

export default function CustomerCommunicationsPage() {
    const [activeTab, setActiveTab] = useState("history");

    const [messages, setMessages] = useState([]);
    const [templates, setTemplates] = useState([]);

    const [loading, setLoading] = useState(true);
    const [templatesLoading, setTemplatesLoading] = useState(false);
    const [error, setError] = useState("");
    const [success, setSuccess] = useState("");

    const [filters, setFilters] = useState({
        status: "",
        channel: "",
        event_type: "",
    });

    const [selectedMessage, setSelectedMessage] = useState(null);
    const [templateModal, setTemplateModal] = useState(false);
    const [editingTemplate, setEditingTemplate] = useState(null);
    const [templateForm, setTemplateForm] = useState(EMPTY_TEMPLATE);
    const [savingTemplate, setSavingTemplate] = useState(false);
    const [retryingId, setRetryingId] = useState(null);

    const loadMessages = useCallback(async () => {
        setLoading(true);
        setError("");

        try {
            const result = await fetchCommunications({
                ...filters,
                page: 1,
                per_page: 50,
            });

            setMessages(
                getRows(result, ["items", "communications", "results"])
            );
        } catch (err) {
            setError(getError(err));
        } finally {
            setLoading(false);
        }
    }, [filters]);

    const loadTemplates = useCallback(async () => {
        setTemplatesLoading(true);

        try {
            const result = await fetchCommunicationTemplates(true);

            setTemplates(
                getRows(result, ["items", "templates", "results"])
            );
        } catch (err) {
            setError(getError(err));
        } finally {
            setTemplatesLoading(false);
        }
    }, []);

    useEffect(() => {
        loadMessages();
    }, [loadMessages]);

    useEffect(() => {
        if (activeTab === "templates") {
            loadTemplates();
        }
    }, [activeTab, loadTemplates]);

    const stats = useMemo(() => ({
        total: messages.length,
        sent: messages.filter(item => item.status === "sent").length,
        queued: messages.filter(item => item.status === "queued").length,
        failed: messages.filter(item => item.status === "failed").length,
    }), [messages]);

    const openDetails = async (message) => {
        setError("");

        try {
            const result = await fetchCommunication(message.id);
            const data = result?.data ?? result;

            setSelectedMessage(data);
        } catch (err) {
            setError(getError(err));
        }
    };

    const handleRetry = async (id) => {
        setRetryingId(id);
        setError("");
        setSuccess("");

        try {
            await retryCommunication(id);
            setSuccess("Message added back to the queue.");
            await loadMessages();
        } catch (err) {
            setError(getError(err));
        } finally {
            setRetryingId(null);
        }
    };

    const openCreateTemplate = () => {
        setEditingTemplate(null);
        setTemplateForm({ ...EMPTY_TEMPLATE });
        setTemplateModal(true);
    };

    const openEditTemplate = (template) => {
        setEditingTemplate(template);
        setTemplateForm({
            name: template.name || "",
            event_type: template.event_type || "service_job.created",
            channel: template.channel || "email",
            language: template.language || "en",
            subject_template: template.subject_template || "",
            body_template: template.body_template || "",
            is_active: template.is_active !== false,
        });
        setTemplateModal(true);
    };

    const handleTemplateSave = async (event) => {
        event.preventDefault();

        setSavingTemplate(true);
        setError("");
        setSuccess("");

        try {
            if (editingTemplate) {
                await updateCommunicationTemplate(
                    editingTemplate.id,
                    templateForm
                );
                setSuccess("Email template updated successfully.");
            } else {
                await createCommunicationTemplate(templateForm);
                setSuccess("Email template created successfully.");
            }

            setTemplateModal(false);
            await loadTemplates();
        } catch (err) {
            setError(getError(err));
        } finally {
            setSavingTemplate(false);
        }
    };

    return (
        <div className="cc-page">

            <section className="cc-heading">
                <div>
                    <span className="cc-eyebrow">CUSTOMER EXPERIENCE</span>
                    <h2>Customer Communications</h2>
                    <p>
                        Manage customer emails, message history and
                        communication templates.
                    </p>
                </div>

                <button
                    className="cc-primary-btn"
                    onClick={openCreateTemplate}
                    type="button"
                >
                    + Create Email Template
                </button>
            </section>

            {error && (
                <div className="cc-alert cc-alert-error">
                    {error}
                    <button onClick={() => setError("")}>×</button>
                </div>
            )}

            {success && (
                <div className="cc-alert cc-alert-success">
                    {success}
                    <button onClick={() => setSuccess("")}>×</button>
                </div>
            )}

            <section className="cc-stats">
                <div className="cc-stat-card">
                    <span>Total messages</span>
                    <strong>{stats.total}</strong>
                    <small>Currently loaded records</small>
                </div>

                <div className="cc-stat-card">
                    <span>Sent</span>
                    <strong className="cc-green">{stats.sent}</strong>
                    <small>Accepted by email server</small>
                </div>

                <div className="cc-stat-card">
                    <span>Queued</span>
                    <strong>{stats.queued}</strong>
                    <small>Waiting for processing</small>
                </div>

                <div className="cc-stat-card">
                    <span>Failed</span>
                    <strong className="cc-red">{stats.failed}</strong>
                    <small>Require attention</small>
                </div>
            </section>

            <section className="cc-panel">

                <div className="cc-tabs">
                    <button
                        className={activeTab === "history" ? "active" : ""}
                        onClick={() => setActiveTab("history")}
                    >
                        Message History
                    </button>

                    <button
                        className={activeTab === "templates" ? "active" : ""}
                        onClick={() => setActiveTab("templates")}
                    >
                        Email Templates
                    </button>
                </div>

                {activeTab === "history" && (
                    <>
                        <div className="cc-toolbar">
                            <div>
                                <h3>Communication History</h3>
                                <p>Review emails generated for your customers.</p>
                            </div>

                            <button
                                className="cc-secondary-btn"
                                onClick={loadMessages}
                                type="button"
                            >
                                ↻ Refresh
                            </button>
                        </div>

                        <div className="cc-filters">
                            <select
                                value={filters.status}
                                onChange={e => setFilters({
                                    ...filters,
                                    status: e.target.value,
                                })}
                            >
                                <option value="">All statuses</option>
                                <option value="queued">Queued</option>
                                <option value="sending">Sending</option>
                                <option value="sent">Sent</option>
                                <option value="failed">Failed</option>
                                <option value="delivered">Delivered</option>
                            </select>

                            <select
                                value={filters.channel}
                                onChange={e => setFilters({
                                    ...filters,
                                    channel: e.target.value,
                                })}
                            >
                                <option value="">All channels</option>
                                <option value="email">Email</option>
                                <option value="whatsapp">WhatsApp</option>
                                <option value="sms">SMS</option>
                            </select>

                            <select
                                value={filters.event_type}
                                onChange={e => setFilters({
                                    ...filters,
                                    event_type: e.target.value,
                                })}
                            >
                                <option value="">All events</option>
                                <option value="service_job.created">
                                    Job Created
                                </option>
                                <option value="service_job.status_changed">
                                    Job Status Changed
                                </option>
                                <option value="service_job.assignment_changed">
                                    Technician Assigned
                                </option>
                            </select>
                        </div>

                        <div className="cc-table-wrap">
                            <table className="cc-table">
                                <thead>
                                    <tr>
                                        <th>Recipient</th>
                                        <th>Event</th>
                                        <th>Channel</th>
                                        <th>Status</th>
                                        <th>Created</th>
                                        <th>Actions</th>
                                    </tr>
                                </thead>

                                <tbody>
                                    {loading ? (
                                        <tr>
                                            <td colSpan="6" className="cc-empty">
                                                Loading communications...
                                            </td>
                                        </tr>
                                    ) : messages.length === 0 ? (
                                        <tr>
                                            <td colSpan="6" className="cc-empty">
                                                No communication records found.
                                            </td>
                                        </tr>
                                    ) : messages.map(message => (
                                        <tr key={message.id}>
                                            <td>
                                                <strong>{message.recipient || "—"}</strong>
                                                <small>{message.subject || "No subject"}</small>
                                            </td>

                                            <td>{message.event_type || "—"}</td>
                                            <td>
                                                <span className="cc-channel">
                                                    {message.channel || "—"}
                                                </span>
                                            </td>
                                            <td>
                                                <StatusBadge status={message.status} />
                                            </td>
                                            <td>{formatDate(message.created_at)}</td>
                                            <td>
                                                <div className="cc-actions">
                                                    <button
                                                        onClick={() => openDetails(message)}
                                                        type="button"
                                                    >
                                                        View
                                                    </button>

                                                    {message.status === "failed" && (
                                                        <button
                                                            className="cc-retry"
                                                            disabled={retryingId === message.id}
                                                            onClick={() => handleRetry(message.id)}
                                                            type="button"
                                                        >
                                                            {retryingId === message.id
                                                                ? "Retrying..."
                                                                : "Retry"}
                                                        </button>
                                                    )}
                                                </div>
                                            </td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        </div>
                    </>
                )}

                {activeTab === "templates" && (
                    <>
                        <div className="cc-toolbar">
                            <div>
                                <h3>Email Templates</h3>
                                <p>
                                    Configure messages triggered by service job events.
                                </p>
                            </div>

                            <button
                                className="cc-secondary-btn"
                                onClick={loadTemplates}
                                type="button"
                            >
                                ↻ Refresh
                            </button>
                        </div>

                        {templatesLoading ? (
                            <div className="cc-empty">Loading templates...</div>
                        ) : templates.length === 0 ? (
                            <div className="cc-empty">
                                No email templates found. Create your first template.
                            </div>
                        ) : (
                            <div className="cc-template-grid">
                                {templates.map(template => (
                                    <article className="cc-template-card" key={template.id}>
                                        <div className="cc-template-top">
                                            <span className="cc-template-icon">✉</span>
                                            <StatusBadge
                                                status={template.is_active ? "active" : "inactive"}
                                            />
                                        </div>

                                        <h3>{template.name}</h3>
                                        <p>{template.event_type}</p>

                                        <div className="cc-template-meta">
                                            <span>{template.channel}</span>
                                            <span>{template.language}</span>
                                        </div>

                                        <button
                                            className="cc-secondary-btn"
                                            onClick={() => openEditTemplate(template)}
                                            type="button"
                                        >
                                            Edit Template
                                        </button>
                                    </article>
                                ))}
                            </div>
                        )}
                    </>
                )}
            </section>

            {selectedMessage && (
                <div
                    className="cc-modal-overlay"
                    onMouseDown={e => {
                        if (e.target === e.currentTarget) {
                            setSelectedMessage(null);
                        }
                    }}
                >
                    <section className="cc-modal">
                        <div className="cc-modal-header">
                            <div>
                                <span className="cc-eyebrow">MESSAGE DETAILS</span>
                                <h3>{selectedMessage.subject || "Customer Message"}</h3>
                            </div>

                            <button
                                onClick={() => setSelectedMessage(null)}
                                type="button"
                            >
                                ×
                            </button>
                        </div>

                        <div className="cc-detail-grid">
                            <div>
                                <span>Recipient</span>
                                <strong>{selectedMessage.recipient || "—"}</strong>
                            </div>
                            <div>
                                <span>Status</span>
                                <StatusBadge status={selectedMessage.status} />
                            </div>
                            <div>
                                <span>Channel</span>
                                <strong>{selectedMessage.channel || "—"}</strong>
                            </div>
                            <div>
                                <span>Created</span>
                                <strong>{formatDate(selectedMessage.created_at)}</strong>
                            </div>
                            <div>
                                <span>Sent</span>
                                <strong>{formatDate(selectedMessage.sent_at)}</strong>
                            </div>
                            <div>
                                <span>Attempts</span>
                                <strong>{selectedMessage.attempt_count ?? 0}</strong>
                            </div>
                        </div>

                        <div className="cc-message-body">
                            <span>Message content</span>
                            <pre>{selectedMessage.message_body || "Message content unavailable."}</pre>
                        </div>

                        {selectedMessage.last_error && (
                            <div className="cc-last-error">
                                <strong>Last delivery error</strong>
                                <p>{selectedMessage.last_error}</p>
                            </div>
                        )}

                        <div className="cc-modal-footer">
                            <button
                                className="cc-secondary-btn"
                                onClick={() => setSelectedMessage(null)}
                                type="button"
                            >
                                Close
                            </button>

                            {selectedMessage.status === "failed" && (
                                <button
                                    className="cc-primary-btn"
                                    disabled={retryingId === selectedMessage.id}
                                    onClick={async () => {
                                        await handleRetry(selectedMessage.id);
                                        setSelectedMessage(null);
                                    }}
                                    type="button"
                                >
                                    Retry Email
                                </button>
                            )}
                        </div>
                    </section>
                </div>
            )}

            {templateModal && (
                <div
                    className="cc-modal-overlay"
                    onMouseDown={e => {
                        if (e.target === e.currentTarget) {
                            setTemplateModal(false);
                        }
                    }}
                >
                    <form className="cc-modal cc-template-form" onSubmit={handleTemplateSave}>
                        <div className="cc-modal-header">
                            <div>
                                <span className="cc-eyebrow">EMAIL CONFIGURATION</span>
                                <h3>{editingTemplate ? "Edit Template" : "Create Email Template"}</h3>
                            </div>

                            <button
                                onClick={() => setTemplateModal(false)}
                                type="button"
                            >
                                ×
                            </button>
                        </div>

                        <label>
                            Template name
                            <input
                                required
                                maxLength="150"
                                value={templateForm.name}
                                onChange={e => setTemplateForm({
                                    ...templateForm,
                                    name: e.target.value,
                                })}
                                placeholder="Example: Job Created Notification"
                            />
                        </label>

                        <label>
                            Trigger event
                            <select
                                value={templateForm.event_type}
                                onChange={e => setTemplateForm({
                                    ...templateForm,
                                    event_type: e.target.value,
                                })}
                            >
                                <option value="service_job.created">Job Created</option>
                                <option value="service_job.status_changed">Job Status Changed</option>
                                <option value="service_job.assignment_changed">Technician Assigned</option>
                            </select>
                        </label>

                        <div className="cc-form-row">
                            <label>
                                Channel
                                <select value="email" disabled>
                                    <option value="email">Email</option>
                                </select>
                            </label>

                            <label>
                                Language
                                <select
                                    value={templateForm.language}
                                    onChange={e => setTemplateForm({
                                        ...templateForm,
                                        language: e.target.value,
                                    })}
                                >
                                    <option value="en">English</option>
                                    <option value="te">Telugu</option>
                                </select>
                            </label>
                        </div>

                        <label>
                            Email subject
                            <input
                                required
                                maxLength="250"
                                value={templateForm.subject_template}
                                onChange={e => setTemplateForm({
                                    ...templateForm,
                                    subject_template: e.target.value,
                                })}
                                placeholder="Your service job {{job_number}} has been created"
                            />
                        </label>

                        <label>
                            Email body
                            <textarea
                                required
                                rows="7"
                                value={templateForm.body_template}
                                onChange={e => setTemplateForm({
                                    ...templateForm,
                                    body_template: e.target.value,
                                })}
                                placeholder={"Hello {{customer.name}},\n\nYour service job {{job.job_number}} has been created."}
                            />
                        </label>

                        <label className="cc-checkbox-label">
                            <input
                                type="checkbox"
                                checked={templateForm.is_active}
                                onChange={e => setTemplateForm({
                                    ...templateForm,
                                    is_active: e.target.checked,
                                })}
                            />
                            Template is active
                        </label>

                        <div className="cc-modal-footer">
                            <button
                                className="cc-secondary-btn"
                                onClick={() => setTemplateModal(false)}
                                type="button"
                            >
                                Cancel
                            </button>

                            <button
                                className="cc-primary-btn"
                                disabled={savingTemplate}
                                type="submit"
                            >
                                {savingTemplate ? "Saving..." : "Save Template"}
                            </button>
                        </div>
                    </form>
                </div>
            )}
        </div>
    );
}
