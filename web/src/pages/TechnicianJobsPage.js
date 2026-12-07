
import React, { useCallback, useEffect, useState } from "react";
import "./TechnicianJobsPage.css";
import JobChecklistPanel from "../components/JobChecklistPanel";
import JobCostingPanel from "../components/JobCostingPanel";
import TechnicianExpenseSubmissionPanel
    from "../components/TechnicianExpenseSubmissionPanel";
import TechnicianStockRequestPanel
    from "../components/TechnicianStockRequestPanel";
const API_URL = "http://127.0.0.1:5001/api/v1";

const STATUS_OPTIONS = {
    received: ["diagnosing"],
    diagnosing: ["waiting_for_parts", "in_repair"],
    waiting_for_parts: ["in_repair"],
    in_repair: ["waiting_for_parts", "quality_check"],
    quality_check: ["in_repair"],
    ready_for_delivery: [],
    delivered: [],
    cancelled: []
};

async function apiRequest(path, options = {}) {
    const token = sessionStorage.getItem("bizpilot_access_token");

    const response = await fetch(`${API_URL}${path}`, {
        ...options,
        headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${token}`,
            ...(options.headers || {})
        }
    });

    let result;

    try {
        result = await response.json();
    } catch {
        throw new Error("Invalid server response.");
    }

    if (!response.ok || result.success === false) {
        throw new Error(
            result.message ||
            result.error ||
            `Request failed (${response.status})`
        );
    }

    return result;
}

function formatStatus(status) {
    return String(status || "received")
        .replaceAll("_", " ")
        .replace(/\b\w/g, letter => letter.toUpperCase());
}

function formatDate(value) {
    if (!value) return "Not scheduled";

    const date = new Date(value);

    if (Number.isNaN(date.getTime())) return value;

    return date.toLocaleString("en-IN", {
        day: "2-digit",
        month: "short",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit"
    });
}

export default function TechnicianJobsPage() {
    const [jobs, setJobs] = useState([]);
    const [pagination, setPagination] = useState({
        page: 1,
        pages: 1,
        total: 0,
        per_page: 10
    });

    const [search, setSearch] = useState("");
    const [statusFilter, setStatusFilter] = useState("all");
    const [page, setPage] = useState(1);

    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

    const [selectedJob, setSelectedJob] = useState(null);
    const [history, setHistory] = useState([]);
    const [detailLoading, setDetailLoading] = useState(false);

    const [diagnosis, setDiagnosis] = useState("");
    const [repairNotes, setRepairNotes] = useState("");
    const [statusNotes, setStatusNotes] = useState("");
    const [nextStatus, setNextStatus] = useState("");

    const [saving, setSaving] = useState(false);
    const [successMessage, setSuccessMessage] = useState("");

    const loadJobs = useCallback(async () => {
        setLoading(true);
        setError("");

        try {
            const params = new URLSearchParams({
                page: String(page),
                per_page: "10",
                status: statusFilter
            });

            if (search.trim()) {
                params.set("search", search.trim());
            }

            const result = await apiRequest(
                `/service-jobs?${params.toString()}`
            );

            const data = result.data || {};

            setJobs(Array.isArray(data.jobs) ? data.jobs : []);

            setPagination(data.pagination || {
                page: 1,
                pages: 1,
                total: 0,
                per_page: 10
            });
        } catch (err) {
            setError(err.message);
        } finally {
            setLoading(false);
        }
    }, [page, search, statusFilter]);

    useEffect(() => {
        loadJobs();
    }, [loadJobs]);

    async function openJob(jobId) {
        setSelectedJob(null);
        setHistory([]);
        setError("");
        setSuccessMessage("");
        setDetailLoading(true);

        try {
            const [jobResult, historyResult] = await Promise.all([
                apiRequest(`/service-jobs/${encodeURIComponent(jobId)}`),
                apiRequest(`/service-jobs/${encodeURIComponent(jobId)}/history`)
            ]);

            const job = jobResult.data;

            setSelectedJob(job);
            setDiagnosis(job.diagnosis || "");
            setRepairNotes(job.repair_notes || "");
            setStatusNotes("");
            setNextStatus("");

            setHistory(
                Array.isArray(historyResult.data)
                    ? historyResult.data
                    : []
            );
        } catch (err) {
            setError(err.message);
        } finally {
            setDetailLoading(false);
        }
    }

    async function saveJob() {
        if (!selectedJob) return;

        setSaving(true);
        setError("");
        setSuccessMessage("");

        const payload = {
            diagnosis,
            repair_notes: repairNotes
        };

        if (nextStatus) {
            payload.status = nextStatus;
            payload.status_notes = statusNotes;
        }

        try {
            const result = await apiRequest(
                `/service-jobs/${encodeURIComponent(selectedJob.id)}`,
                {
                    method: "PATCH",
                    body: JSON.stringify(payload)
                }
            );

            setSelectedJob(result.data);
            setDiagnosis(result.data.diagnosis || "");
            setRepairNotes(result.data.repair_notes || "");
            setNextStatus("");
            setStatusNotes("");

            const historyResult = await apiRequest(
                `/service-jobs/${encodeURIComponent(selectedJob.id)}/history`
            );

            setHistory(
                Array.isArray(historyResult.data)
                    ? historyResult.data
                    : []
            );

            setSuccessMessage("Job updated successfully.");
            await loadJobs();
        } catch (err) {
            setError(err.message);
        } finally {
            setSaving(false);
        }
    }

    const availableStatuses = selectedJob
        ? STATUS_OPTIONS[selectedJob.status] || []
        : [];
function openCustomerLocation(job) {
    const latitude = Number(job.service_latitude);
    const longitude = Number(job.service_longitude);

    let destination = "";

    if (
        job.service_latitude !== null &&
        job.service_latitude !== undefined &&
        job.service_longitude !== null &&
        job.service_longitude !== undefined &&
        Number.isFinite(latitude) &&
        Number.isFinite(longitude) &&
        latitude >= -90 &&
        latitude <= 90 &&
        longitude >= -180 &&
        longitude <= 180
    ) {
        destination = `${latitude},${longitude}`;
    } else if (job.service_address?.trim()) {
        destination = job.service_address.trim();
    }

    if (!destination) {
        setError("Customer service location is not available for this job.");
        return;
    }

    const url = `https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(destination)}&travelmode=driving`;

    window.open(url, "_blank", "noopener,noreferrer");
}
    return (
        <div className="technician-jobs">

            <div className="tj-heading">
                <div>
                    <span>TECHNICIAN WORKSPACE / MY WORK</span>
                    <h1>My Assigned Jobs</h1>
                    <p>
                        View your assigned repair work and update job progress.
                    </p>
                </div>

                <button
                    className="tj-refresh"
                    onClick={loadJobs}
                    disabled={loading}
                >
                    ↻ Refresh
                </button>
            </div>

            <div className="tj-toolbar">
                <input
                    type="search"
                    value={search}
                    placeholder="Search job number, device or customer..."
                    onChange={event => {
                        setSearch(event.target.value);
                        setPage(1);
                    }}
                />

                <select
                    value={statusFilter}
                    onChange={event => {
                        setStatusFilter(event.target.value);
                        setPage(1);
                    }}
                >
                    <option value="all">All statuses</option>
                    <option value="received">Received</option>
                    <option value="diagnosing">Diagnosing</option>
                    <option value="waiting_for_parts">Waiting for parts</option>
                    <option value="in_repair">In repair</option>
                    <option value="quality_check">Quality check</option>
                    <option value="ready_for_delivery">Ready for delivery</option>
                    <option value="delivered">Delivered</option>
                    <option value="cancelled">Cancelled</option>
                </select>
            </div>

            <div className="tj-results-count">
                {pagination.total} assigned job(s)
            </div>

            {error && (
                <div className="tj-error">
                    {error}
                    <button onClick={() => setError("")}>×</button>
                </div>
            )}

            {loading ? (
                <div className="tj-empty">Loading assigned jobs...</div>
            ) : jobs.length === 0 ? (
                <div className="tj-empty">
                    <div className="tj-empty-icon">▣</div>
                    <h3>No assigned jobs found</h3>
                    <p>
                        New jobs assigned to you will appear here.
                    </p>
                </div>
            ) : (
                <div className="tj-list">
                    {jobs.map(job => (
                        <article className="tj-card" key={job.id}>
                            <div className="tj-card-top">
                                <strong>{job.job_number}</strong>

                                <span className={`tj-status ${job.status}`}>
                                    {formatStatus(job.status)}
                                </span>
                            </div>

                            <h3>
                                {[job.brand, job.model]
                                    .filter(Boolean)
                                    .join(" ") || job.device_type}
                            </h3>

                            <p className="tj-device">
                                {job.device_type} · {job.job_category}
                            </p>

                            <div className="tj-card-info">
                                <div>
                                    <small>Customer</small>
                                    <strong>{job.customer_name || "—"}</strong>
                                </div>

                                <div>
                                    <small>Service mode</small>
                                    <strong>
                                        {job.service_mode === "on_site"
                                            ? "On-site"
                                            : "Workshop"}
                                    </strong>
                                </div>

                                <div>
                                    <small>Priority</small>
                                    <strong className={`tj-priority ${job.priority}`}>
                                        {formatStatus(job.priority)}
                                    </strong>
                                </div>
                            </div>

                            <div className="tj-card-bottom">
                                <small>
                                    {job.scheduled_visit_at
                                        ? `Visit: ${formatDate(job.scheduled_visit_at)}`
                                        : `Created: ${formatDate(job.created_at)}`}
                                </small>

                                <button onClick={() => openJob(job.id)}>
                                    View details →
                                </button>
                            </div>
                        </article>
                    ))}
                </div>
            )}

            {!loading && pagination.pages > 1 && (
                <div className="tj-pagination">
                    <button
                        disabled={page <= 1}
                        onClick={() => setPage(value => value - 1)}
                    >
                        Previous
                    </button>

                    <span>
                        Page {pagination.page} of {pagination.pages}
                    </span>

                    <button
                        disabled={page >= pagination.pages}
                        onClick={() => setPage(value => value + 1)}
                    >
                        Next
                    </button>
                </div>
            )}

            {detailLoading && (
                <div className="tj-modal-backdrop">
                    <div className="tj-modal tj-loading-modal">
                        Loading job details...
                    </div>
                </div>
            )}

            {selectedJob && (
                <div
                    className="tj-modal-backdrop"
                    onMouseDown={event => {
                        if (event.target === event.currentTarget) {
                            setSelectedJob(null);
                        }
                    }}
                >
                    <section className="tj-modal">
                        <div className="tj-modal-header">
                            <div>
                                <span>JOB DETAILS</span>
                                <h2>{selectedJob.job_number}</h2>
                            </div>

                            <button
                                className="tj-close"
                                onClick={() => setSelectedJob(null)}
                            >
                                ×
                            </button>
                        </div>

                        <div className="tj-detail-grid">
                            <div>
                                <small>Device</small>
                                <strong>
                                    {[
                                        selectedJob.brand,
                                        selectedJob.model
                                    ].filter(Boolean).join(" ") ||
                                        selectedJob.device_type}
                                </strong>
                            </div>

                            <div>
                                <small>Category</small>
                                <strong>{selectedJob.job_category}</strong>
                            </div>

                            <div>
                                <small>Customer</small>
                                <strong>{selectedJob.customer_name || "—"}</strong>
                            </div>

                            <div>
                                <small>Customer phone</small>
                                <strong>{selectedJob.customer_phone || "—"}</strong>
                            </div>

                            <div>
                                <small>Service mode</small>
                                <strong>
                                    {selectedJob.service_mode === "on_site"
                                        ? "On-site"
                                        : "Workshop"}
                                </strong>
                            </div>

                            <div>
                                <small>Scheduled visit</small>
                                <strong>
                                    {formatDate(selectedJob.scheduled_visit_at)}
                                </strong>
                            </div>
                        </div>

{selectedJob.service_mode === "on_site" && (
    <section className="tj-location-card">

        <div className="tj-location-heading">
            <div className="tj-location-icon">
                <span>⌖</span>
            </div>

            <div>
                <h3>Customer service location</h3>
                <p>Location for your scheduled on-site visit</p>
            </div>
        </div>

        <div className="tj-location-address">
            <span>Service address</span>

            <p>
                {selectedJob.service_address ||
                    "Customer address has not been provided."}
            </p>
        </div>

        <div className="tj-location-coordinates">
            <div>
                <small>Latitude</small>
                <strong>
                    {selectedJob.service_latitude ?? "Not available"}
                </strong>
            </div>

            <div>
                <small>Longitude</small>
                <strong>
                    {selectedJob.service_longitude ?? "Not available"}
                </strong>
            </div>
        </div>

        {selectedJob.scheduled_visit_at && (
            <div className="tj-location-schedule">
                <span>Scheduled visit</span>
                <strong>
                    {formatDate(selectedJob.scheduled_visit_at)}
                </strong>
            </div>
        )}

        <button
            type="button"
            className="tj-navigation-button"
            onClick={() => openCustomerLocation(selectedJob)}
            disabled={
                !selectedJob.service_address &&
                (
                    selectedJob.service_latitude == null ||
                    selectedJob.service_longitude == null
                )
            }
        >
            <span>⌖</span>
            Navigate to customer location
            <span>↗</span>
        </button>

        {(
            selectedJob.service_latitude == null ||
            selectedJob.service_longitude == null
        ) && (
            <p className="tj-location-warning">
                GPS coordinates are unavailable. Navigation will use the
                saved address if one is available.
            </p>
        )}

    </section>
)}

                        {selectedJob.service_address && (
                            <div className="tj-description">
                                <small>Service address</small>
                                <p>{selectedJob.service_address}</p>
                            </div>
                        )}

                        <div className="tj-description">
                            <small>Reported issue</small>
                            <p>{selectedJob.reported_issue || "No issue description"}</p>
                        </div>

                        <label className="tj-field">
                            Diagnosis
                            <textarea
                                rows="3"
                                value={diagnosis}
                                onChange={event => setDiagnosis(event.target.value)}
                                placeholder="Enter your diagnosis..."
                            />
                        </label>

                        <label className="tj-field">
                            Repair notes
                            <textarea
                                rows="3"
                                value={repairNotes}
                                onChange={event => setRepairNotes(event.target.value)}
                                placeholder="Add repair notes..."
                            />
                        </label>

<JobChecklistPanel
    jobId={selectedJob.id}
    role="technician"
/>

<JobCostingPanel
    jobId={selectedJob.id}
    role="technician"
/>

<TechnicianExpenseSubmissionPanel
    jobId={selectedJob.id}
/>
<TechnicianStockRequestPanel
    jobId={selectedJob.id}
/>
                        {availableStatuses.length > 0 && (
                            <div className="tj-status-update">
                                <label className="tj-field">
                                    Update job status
                                    <select
                                        value={nextStatus}
                                        onChange={event => setNextStatus(event.target.value)}
                                    >
                                        <option value="">Keep current status</option>

                                        {availableStatuses.map(status => (
                                            <option key={status} value={status}>
                                                {formatStatus(status)}
                                            </option>
                                        ))}
                                    </select>
                                </label>

                                {nextStatus && (
                                    <label className="tj-field">
                                        Status update notes
                                        <textarea
                                            rows="2"
                                            value={statusNotes}
                                            onChange={event => setStatusNotes(event.target.value)}
                                            placeholder="Describe the work completed or reason for the update..."
                                        />
                                    </label>
                                )}
                            </div>
                        )}

                        <div className="tj-history">
                            <h3>Job status history</h3>

                            {history.length === 0 ? (
                                <p>No status history available.</p>
                            ) : (
                                history.map(item => (
                                    <div className="tj-history-item" key={item.id}>
                                        <span className="tj-history-dot" />
                                        <div>
                                            <strong>
                                                {formatStatus(item.new_status)}
                                            </strong>

                                            <small>
                                                {formatDate(item.created_at)}
                                            </small>

                                            {item.notes && <p>{item.notes}</p>}
                                        </div>
                                    </div>
                                ))
                            )}
                        </div>

                        {successMessage && (
                            <div className="tj-success">
                                {successMessage}
                            </div>
                        )}

                        <div className="tj-modal-actions">
                            <button
                                className="tj-cancel"
                                onClick={() => setSelectedJob(null)}
                            >
                                Close
                            </button>

                            <button
                                className="tj-save"
                                onClick={saveJob}
                                disabled={saving}
                            >
                                {saving ? "Saving..." : "Save changes"}
                            </button>
                        </div>
                    </section>
                </div>
            )}
        </div>
    );
}
