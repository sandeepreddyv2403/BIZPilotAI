
import React, { useCallback, useEffect, useState } from "react";

import {
    fetchServiceJobs,
    fetchServiceJob,
    createServiceJob,
    updateServiceJob,
    fetchServiceJobHistory,
    fetchJobCustomers,
    fetchJobTechnicians,
    fetchServiceJobSlaPolicies,
    updateServiceJobSlaPolicies,
    fetchServiceJobSlaSummary,
    fetchTechnicianSuggestions,
    assignServiceJobTechnician,
} from "../api/serviceJobApi";

import LocationPicker from "../components/LocationPicker";
import "./ServiceJobsPage.css";
import JobChecklistPanel from "../components/JobChecklistPanel";
import JobCostingPanel from "../components/JobCostingPanel";

const STATUSES = [
    "received",
    "diagnosing",
    "waiting_for_parts",
    "in_repair",
    "quality_check",
    "ready_for_delivery",
    "delivered",
    "cancelled",
];

const PRIORITIES = ["low", "normal", "high", "urgent"];

const STATUS_LABELS = {
    received: "Received",
    diagnosing: "Diagnosing",
    waiting_for_parts: "Waiting for parts",
    in_repair: "In repair",
    quality_check: "Quality check",
    ready_for_delivery: "Ready for delivery",
    delivered: "Delivered",
    cancelled: "Cancelled",
};

const EMPTY_FORM = {
    customer_id: "",
    job_category: "",
    device_type: "",
    brand: "",
    model: "",
    serial_number: "",
    imei_number: "",
    reported_issue: "",
    priority: "normal",
    assigned_technician_id: "",
    estimated_cost: "0",
    advance_amount: "0",
    expected_delivery_at: "",
    accessories: "",
    service_mode: "workshop",
    service_address: "",
    service_latitude: null,
    service_longitude: null,
    scheduled_visit_at: "",
};

function formatMoney(value) {
    return new Intl.NumberFormat("en-IN", {
        style: "currency",
        currency: "INR",
        maximumFractionDigits: 2,
    }).format(Number(value || 0));
}

function formatSlaDuration(minutes) {
    if (minutes == null) return "—";
    const value = Math.max(0, Number(minutes));
    const days = Math.floor(value / 1440);
    const hours = Math.floor((value % 1440) / 60);
    const mins = value % 60;
    if (days) return `${days}d ${hours}h`;
    if (hours) return `${hours}h ${mins}m`;
    return `${mins}m`;
}

function formatDate(value) {
    if (!value) return "—";

    return new Date(value).toLocaleDateString("en-IN", {
        day: "2-digit",
        month: "short",
        year: "numeric",
    });
}

function StatusBadge({ status }) {
    return (
        <span className={`sj-status sj-status-${status}`}>
            {STATUS_LABELS[status] || status}
        </span>
    );
}

function PriorityBadge({ priority }) {
    return (
        <span className={`sj-priority sj-priority-${priority}`}>
            {priority}
        </span>
    );
}

export default function ServiceJobsPage({ initialJobId = null }) {
    const [jobs, setJobs] = useState([]);
    const [pagination, setPagination] = useState({
        page: 1,
        per_page: 10,
        total: 0,
        pages: 0,
    });

    const [search, setSearch] = useState("");
    const [statusFilter, setStatusFilter] = useState("all");
    const [priorityFilter, setPriorityFilter] = useState("all");

    const [customers, setCustomers] = useState([]);
    const [technicians, setTechnicians] = useState([]);

    const [loading, setLoading] = useState(true);
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState("");
    const [success, setSuccess] = useState("");

    const [showCreate, setShowCreate] = useState(false);
    const [selectedJob, setSelectedJob] = useState(null);
    const [history, setHistory] = useState([]);
    const [slaSummary, setSlaSummary] = useState({});
    const [slaPolicies, setSlaPolicies] = useState([]);
    const [showSlaSettings, setShowSlaSettings] = useState(false);
    const [slaSaving, setSlaSaving] = useState(false);

    const [technicianSuggestions, setTechnicianSuggestions] = useState([]);
    const [suggestionsLoading, setSuggestionsLoading] = useState(false);
    const [suggestionsLoaded, setSuggestionsLoaded] = useState(false);
    const [assigningSuggestedTechnician, setAssigningSuggestedTechnician] =
        useState(null);

    const [form, setForm] = useState(EMPTY_FORM);

    const loadJobs = useCallback(async () => {
        setLoading(true);
        setError("");

        try {
            const result = await fetchServiceJobs({
                page: pagination.page,
                perPage: pagination.per_page,
                search,
                status: statusFilter,
                priority: priorityFilter,
            });

            setJobs(result.jobs || []);
setPagination((previous) => {
    const next = {
        ...previous,
        ...(result.pagination || {}),
    };

    const unchanged =
        previous.page === next.page &&
        previous.per_page === next.per_page &&
        previous.total === next.total &&
        previous.pages === next.pages;

    return unchanged ? previous : next;
});
        } catch (err) {
            setError(err.message || "Unable to load service jobs");
        } finally {
            setLoading(false);
        }
    }, [
        pagination.page,
        pagination.per_page,
        search,
        statusFilter,
        priorityFilter,
    ]);

    useEffect(() => {
        loadJobs();
    }, [loadJobs]);

    const loadSlaData = useCallback(async () => {
        try {
            const [summary, policies] = await Promise.all([
                fetchServiceJobSlaSummary(),
                fetchServiceJobSlaPolicies(),
            ]);
            setSlaSummary(summary || {});
            setSlaPolicies((policies || []).map((item) => ({
                ...item,
                target_hours: Number(item.target_hours || 0),
            })));
        } catch (err) {
            // SLA is an additional panel; do not block the existing jobs screen.
            console.warn("Unable to load SLA information:", err.message);
        }
    }, []);

    useEffect(() => {
        loadSlaData();
    }, [loadSlaData]);

    async function saveSlaSettings() {
        setSlaSaving(true);
        setError("");
        try {
            const updated = await updateServiceJobSlaPolicies(
                slaPolicies.map((item) => ({
                    priority: item.priority,
                    target_minutes: Math.round(Number(item.target_hours) * 60),
                }))
            );
            setSlaPolicies(updated.map((item) => ({
                ...item,
                target_hours: Number(item.target_hours || 0),
            })));
            setShowSlaSettings(false);
            setSuccess("SLA targets updated. New jobs will use these targets.");
            await loadSlaData();
        } catch (err) {
            setError(err.message || "Unable to update SLA settings");
        } finally {
            setSlaSaving(false);
        }
    }

    function updateSlaTarget(priority, hours) {
        setSlaPolicies((current) => current.map((item) =>
            item.priority === priority ? { ...item, target_hours: hours } : item
        ));
    }

    useEffect(() => {
        async function loadFormOptions() {
            try {
                const [customerList, technicianList] =
                    await Promise.all([
                        fetchJobCustomers(),
                        fetchJobTechnicians(),
                    ]);

                setCustomers(customerList);
                setTechnicians(technicianList);
            } catch (err) {
                setError(err.message || "Unable to load form options");
            }
        }

        loadFormOptions();
    }, []);

    function updateForm(key, value) {
        setForm((previous) => ({
            ...previous,
            [key]: value,
        }));
    }

    async function handleCreateJob(event) {
        event.preventDefault();

        setSaving(true);
        setError("");
        setSuccess("");

        try {
            const payload = {
                customer_id: form.customer_id,
                service_mode: form.service_mode,
                service_address: form.service_mode === "on_site"
                    ? form.service_address.trim()
                    : null,
                service_latitude: form.service_mode === "on_site" ? form.service_latitude : null,
                service_longitude: form.service_mode === "on_site" ? form.service_longitude : null,
                scheduled_visit_at: form.service_mode === "on_site" && form.scheduled_visit_at
                    ? new Date(form.scheduled_visit_at).toISOString()
                    : null,
                job_category: form.job_category.trim(),
                device_type: form.device_type.trim(),
                brand: form.brand.trim(),
                model: form.model.trim(),
                serial_number: form.serial_number.trim(),
                imei_number: form.imei_number.trim(),
                reported_issue: form.reported_issue.trim(),
                priority: form.priority,
                assigned_technician_id:
                    form.assigned_technician_id || null,
                estimated_cost: Number(form.estimated_cost || 0),
                advance_amount: Number(form.advance_amount || 0),
                expected_delivery_at: form.expected_delivery_at
                    ? new Date(form.expected_delivery_at).toISOString()
                    : null,
                accessories: form.accessories
                    .split(",")
                    .map((item) => item.trim())
                    .filter(Boolean),
            };

            await createServiceJob(payload);

            setShowCreate(false);
            setForm(EMPTY_FORM);
            setPagination((previous) => ({
                ...previous,
                page: 1,
            }));

            setSuccess("Service job created successfully.");
            await loadJobs();
            await loadSlaData();
        } catch (err) {
            setError(err.message || "Unable to create service job");
        } finally {
            setSaving(false);
        }
    }

    async function openJob(jobId) {
        setError("");
        setSelectedJob(null);
        setHistory([]);

        try {
            const [job, jobHistory] = await Promise.all([
                fetchServiceJob(jobId),
                fetchServiceJobHistory(jobId),
            ]);

            setSelectedJob(job);
            setHistory(Array.isArray(jobHistory) ? jobHistory : []);
        } catch (err) {
            setError(err.message || "Unable to load job details");
        }
    }

    useEffect(() => {
        if (initialJobId) {
            openJob(initialJobId);
        }
    }, [initialJobId]);

    async function changeStatus(job, newStatus) {
        if (!newStatus || newStatus === job.status) return;

        setSaving(true);
        setError("");
        setSuccess("");

        try {
            await updateServiceJob(job.id, {
                status: newStatus,
            });

            setSuccess("Job status updated successfully.");

            if (selectedJob?.id === job.id) {
                await openJob(job.id);
            }

            await loadJobs();
            await loadSlaData();
        } catch (err) {
            setError(err.message || "Unable to update job status");
        } finally {
            setSaving(false);
        }
    }

    async function reassignTechnician(job, technicianId) {
    const currentTechnicianId = job.assigned_technician_id || "";

    if (technicianId === currentTechnicianId) return;

    setSaving(true);
    setError("");
    setSuccess("");

    try {
        await updateServiceJob(job.id, {
            assigned_technician_id: technicianId || null,
        });

        setSuccess(
            technicianId
                ? "Technician reassigned successfully."
                : "Technician assignment removed successfully."
        );

        // Refresh the job details and the jobs table.
        await openJob(job.id);
        await loadJobs();
    } catch (err) {
        setError(err.message || "Unable to reassign technician");
    } finally {
        setSaving(false);
    }
}


async function suggestBestTechnician(job) {
    setSuggestionsLoading(true);
    setSuggestionsLoaded(false);
    setTechnicianSuggestions([]);
    setError("");

    try {
        const suggestions = await fetchTechnicianSuggestions(job.id);

        setTechnicianSuggestions(suggestions);
        setSuggestionsLoaded(true);

        if (suggestions.length === 0) {
            setSuccess("No active technicians are available for recommendation.");
        }
    } catch (err) {
        setError(err.message || "Unable to generate technician suggestions");
    } finally {
        setSuggestionsLoading(false);
    }
}

async function assignSuggestedTechnician(job, technicianId) {
    if (!technicianId) return;

    setAssigningSuggestedTechnician(technicianId);
    setError("");
    setSuccess("");

    try {
        await assignServiceJobTechnician(job.id, technicianId);

        setSuccess("Recommended technician assigned successfully.");

        // Refresh job details and service-job list.
        const updatedJob = await fetchServiceJob(job.id);
        setSelectedJob(updatedJob);

        await loadJobs();
    } catch (err) {
        setError(err.message || "Unable to assign recommended technician");
    } finally {
        setAssigningSuggestedTechnician(null);
    }
}
    const totalJobs = pagination.total || 0;
    const activeJobs = jobs.filter(
        (job) => !["delivered", "cancelled"].includes(job.status)
    ).length;
    const urgentJobs = jobs.filter(
        (job) => job.priority === "urgent"
    ).length;

    return (
        <div className="sj-page">
            <div className="sj-heading">
                <div>
                    <span className="sj-eyebrow">WORKSHOP MANAGEMENT</span>
                    <h1>Service Jobs</h1>
                    <p>
                        Manage repairs, assign technicians and track
                        every service job.
                    </p>
                </div>

                <div className="sj-heading-actions">
                    <button
                        className="sj-secondary-btn"
                        onClick={() => setShowSlaSettings(true)}
                    >
                        SLA settings
                    </button>
                    <button
                        className="sj-primary-btn"
                        onClick={() => {
                            setError("");
                            setShowCreate(true);
                        }}
                    >
                        <span>＋</span> Create service job
                    </button>
                </div>
            </div>

            {error && (
                <div className="sj-alert sj-alert-error">
                    {error}
                    <button onClick={() => setError("")}>×</button>
                </div>
            )}

            {success && (
                <div className="sj-alert sj-alert-success">
                    {success}
                    <button onClick={() => setSuccess("")}>×</button>
                </div>
            )}

            <div className="sj-stats">
                <div className="sj-stat-card">
                    <span>Total service jobs</span>
                    <strong>{totalJobs}</strong>
                    <small>Across your business</small>
                </div>

                <div className="sj-stat-card">
                    <span>Active jobs on this page</span>
                    <strong>{activeJobs}</strong>
                    <small>Currently in progress</small>
                </div>

                <div className="sj-stat-card">
                    <span>Urgent jobs on this page</span>
                    <strong>{urgentJobs}</strong>
                    <small>Need priority attention</small>
                </div>
            </div>

            <section className="sj-sla-summary">
                <div className="sj-sla-summary-heading">
                    <div>
                        <span className="sj-eyebrow">SERVICE LEVEL TRACKING</span>
                        <h2>SLA overview</h2>
                    </div>
                    <small>Deadlines are calculated from each job's priority</small>
                </div>
                <div className="sj-sla-summary-grid">
                    <div><span>Active jobs with SLA</span><strong>{slaSummary.active_jobs_with_sla ?? "—"}</strong></div>
                    <div><span>On track</span><strong>{slaSummary.on_track ?? "—"}</strong></div>
                    <div><span>Due within 4 hours</span><strong>{slaSummary.due_soon_within_4_hours ?? "—"}</strong></div>
                    <div><span>Overdue</span><strong className={(slaSummary.overdue || 0) > 0 ? "is-overdue" : ""}>{slaSummary.overdue ?? "—"}</strong></div>
                </div>
            </section>

            <section className="sj-panel">
                <div className="sj-toolbar">
                    <div>
                        <h2>All service jobs</h2>
                        <p>Search and manage your repair orders.</p>
                    </div>

                    <div className="sj-filters">
                        <input
                            type="search"
                            placeholder="Search job, device or customer..."
                            value={search}
                            onChange={(event) => {
                                setSearch(event.target.value);
                                setPagination((previous) => ({
                                    ...previous,
                                    page: 1,
                                }));
                            }}
                        />

                        <select
                            value={statusFilter}
                            onChange={(event) => {
                                setStatusFilter(event.target.value);
                                setPagination((previous) => ({
                                    ...previous,
                                    page: 1,
                                }));
                            }}
                        >
                            <option value="all">All statuses</option>
                            {STATUSES.map((status) => (
                                <option key={status} value={status}>
                                    {STATUS_LABELS[status]}
                                </option>
                            ))}
                        </select>

                        <select
                            value={priorityFilter}
                            onChange={(event) => {
                                setPriorityFilter(event.target.value);
                                setPagination((previous) => ({
                                    ...previous,
                                    page: 1,
                                }));
                            }}
                        >
                            <option value="all">All priorities</option>
                            {PRIORITIES.map((priority) => (
                                <option key={priority} value={priority}>
                                    {priority.charAt(0).toUpperCase() +
                                        priority.slice(1)}
                                </option>
                            ))}
                        </select>
                    </div>
                </div>

                <div className="sj-table-wrap">
                    <table className="sj-table">
                        <thead>
                            <tr>
                                <th>JOB DETAILS</th>
                                <th>CUSTOMER</th>
                                <th>TECHNICIAN</th>
                                <th>STATUS</th>
                                <th>PRIORITY</th>
                                <th>ESTIMATED COST</th>
                                <th>CREATED</th>
                                <th></th>
                            </tr>
                        </thead>

                        <tbody>
                            {loading ? (
                                <tr>
                                    <td colSpan="8" className="sj-empty">
                                        Loading service jobs...
                                    </td>
                                </tr>
                            ) : jobs.length === 0 ? (
                                <tr>
                                    <td colSpan="8" className="sj-empty">
                                        <div className="sj-empty-icon">⌁</div>
                                        <strong>No service jobs found</strong>
                                        <p>
                                            Create your first repair job to
                                            get started.
                                        </p>
                                    </td>
                                </tr>
                            ) : (
                                jobs.map((job) => (
                                    <tr key={job.id}>
                                        <td>
                                            <button
                                                className="sj-job-link"
                                                onClick={() => openJob(job.id)}
                                            >
                                                {job.job_number}
                                            </button>
                                            <small>
                                                {job.device_type}
                                                {job.brand
                                                    ? ` · ${job.brand}`
                                                    : ""}
                                            </small>
                                        </td>

                                        <td>
                                            <strong>
                                                {job.customer_name || "—"}
                                            </strong>
                                            <small>
                                                {job.customer_phone || ""}
                                            </small>
                                        </td>

                                        <td>
                                            {job.technician_name || (
                                                <span className="sj-unassigned">
                                                    Unassigned
                                                </span>
                                            )}
                                        </td>

                                        <td>
                                            <StatusBadge status={job.status} />
                                        </td>

                                        <td>
                                            <PriorityBadge
                                                priority={job.priority}
                                            />
                                        </td>

                                        <td>
                                            {formatMoney(job.estimated_cost)}
                                        </td>

                                        <td>{formatDate(job.created_at)}</td>

                                        <td>
                                            <button
                                                className="sj-view-btn"
                                                onClick={() => openJob(job.id)}
                                            >
                                                View
                                            </button>
                                        </td>
                                    </tr>
                                ))
                            )}
                        </tbody>
                    </table>
                </div>

                <div className="sj-pagination">
                    <span>
                        Page {pagination.page} of{" "}
                        {Math.max(pagination.pages || 0, 1)}
                    </span>

                    <div>
                        <button
                            disabled={pagination.page <= 1 || loading}
                            onClick={() =>
                                setPagination((previous) => ({
                                    ...previous,
                                    page: previous.page - 1,
                                }))
                            }
                        >
                            Previous
                        </button>

                        <button
                            disabled={
                                pagination.page >= pagination.pages ||
                                loading ||
                                pagination.pages === 0
                            }
                            onClick={() =>
                                setPagination((previous) => ({
                                    ...previous,
                                    page: previous.page + 1,
                                }))
                            }
                        >
                            Next
                        </button>
                    </div>
                </div>
            </section>

            {showCreate && (
                <div className="sj-overlay">
                    <form
                        className="sj-modal sj-create-modal"
                        onSubmit={handleCreateJob}
                    >
                        <div className="sj-modal-header">
                            <div>
                                <span className="sj-eyebrow">
                                    NEW REPAIR ORDER
                                </span>
                                <h2>Create service job</h2>
                                <p>
                                    Enter the customer and device details.
                                </p>
                            </div>

                            <button
                                type="button"
                                className="sj-close"
                                onClick={() => setShowCreate(false)}
                            >
                                ×
                            </button>
                        </div>

                        <div className="sj-form-grid">
                            <label className="sj-field sj-full">
                                Customer *
                                <select
                                    required
                                    value={form.customer_id}
                                    onChange={(event) =>
                                        updateForm(
                                            "customer_id",
                                            event.target.value
                                        )
                                    }
                                >
                                    <option value="">
                                        Select a customer
                                    </option>
                                    {customers.map((customer) => (
                                        <option
                                            key={customer.id}
                                            value={customer.id}
                                        >
                                            {customer.customer_name} —{" "}
                                            {customer.phone}
                                        </option>
                                    ))}
                                </select>
                            </label>

                            <label className="sj-field">
                                Service mode *
                                <select
                                    required
                                    value={form.service_mode}
                                    onChange={(event) =>
                                        updateForm("service_mode", event.target.value)
                                    }
                                >
                                    <option value="workshop">Workshop service</option>
                                    <option value="on_site">On-site service</option>
                                </select>
                            </label>

                            {form.service_mode === "on_site" && (
                                <>
                                    <div className="sj-field sj-full">
                                        <span>Customer service location *</span>
                                        <LocationPicker
                                            required
                                            address={form.service_address}
                                            latitude={form.service_latitude}
                                            longitude={form.service_longitude}
                                            onChange={(location) => setForm((previous) => ({
                                                ...previous,
                                                service_address: location.address,
                                                service_latitude: location.latitude,
                                                service_longitude: location.longitude,
                                            }))}
                                        />
                                    </div>

                                    <label className="sj-field sj-full">
                                        Preferred visit date and time
                                        <input
                                            type="datetime-local"
                                            value={form.scheduled_visit_at}
                                            onChange={(event) =>
                                                updateForm("scheduled_visit_at", event.target.value)
                                            }
                                        />
                                    </label>
                                </>
                            )}

                            <label className="sj-field">
                                Job category *
                                <input
                                    required
                                    maxLength="80"
                                    placeholder="e.g. Screen replacement"
                                    value={form.job_category}
                                    onChange={(event) =>
                                        updateForm(
                                            "job_category",
                                            event.target.value
                                        )
                                    }
                                />
                            </label>

                            <label className="sj-field">
                                Device type *
                                <input
                                    required
                                    maxLength="100"
                                    placeholder="e.g. Mobile phone"
                                    value={form.device_type}
                                    onChange={(event) =>
                                        updateForm(
                                            "device_type",
                                            event.target.value
                                        )
                                    }
                                />
                            </label>

                            <label className="sj-field">
                                Brand
                                <input
                                    maxLength="100"
                                    placeholder="e.g. Samsung"
                                    value={form.brand}
                                    onChange={(event) =>
                                        updateForm("brand", event.target.value)
                                    }
                                />
                            </label>

                            <label className="sj-field">
                                Model
                                <input
                                    maxLength="100"
                                    placeholder="Device model"
                                    value={form.model}
                                    onChange={(event) =>
                                        updateForm("model", event.target.value)
                                    }
                                />
                            </label>

                            <label className="sj-field">
                                Serial number
                                <input
                                    maxLength="120"
                                    value={form.serial_number}
                                    onChange={(event) =>
                                        updateForm(
                                            "serial_number",
                                            event.target.value
                                        )
                                    }
                                />
                            </label>

                            <label className="sj-field">
                                IMEI number
                                <input
                                    maxLength="30"
                                    value={form.imei_number}
                                    onChange={(event) =>
                                        updateForm(
                                            "imei_number",
                                            event.target.value
                                        )
                                    }
                                />
                            </label>

                            <label className="sj-field sj-full">
                                Reported issue *
                                <textarea
                                    required
                                    rows="3"
                                    placeholder="Describe the problem reported by the customer..."
                                    value={form.reported_issue}
                                    onChange={(event) =>
                                        updateForm(
                                            "reported_issue",
                                            event.target.value
                                        )
                                    }
                                />
                            </label>

                            <label className="sj-field">
                                Priority
                                <select
                                    value={form.priority}
                                    onChange={(event) =>
                                        updateForm("priority", event.target.value)
                                    }
                                >
                                    {PRIORITIES.map((priority) => (
                                        <option
                                            key={priority}
                                            value={priority}
                                        >
                                            {priority.charAt(0).toUpperCase() +
                                                priority.slice(1)}
                                        </option>
                                    ))}
                                </select>
                            </label>

                            <label className="sj-field">
                                Assign technician
                                <select
                                    value={form.assigned_technician_id}
                                    onChange={(event) =>
                                        updateForm(
                                            "assigned_technician_id",
                                            event.target.value
                                        )
                                    }
                                >
                                    <option value="">Unassigned</option>
                                    {technicians.map((technician) => (
                                        <option
                                            key={technician.id}
                                            value={technician.id}
                                        >
                                            {technician.full_name}
                                        </option>
                                    ))}
                                </select>
                            </label>

                            <label className="sj-field">
                                Estimated cost (₹)
                                <input
                                    type="number"
                                    min="0"
                                    step="0.01"
                                    value={form.estimated_cost}
                                    onChange={(event) =>
                                        updateForm(
                                            "estimated_cost",
                                            event.target.value
                                        )
                                    }
                                />
                            </label>

                            <label className="sj-field">
                                Advance amount (₹)
                                <input
                                    type="number"
                                    min="0"
                                    step="0.01"
                                    value={form.advance_amount}
                                    onChange={(event) =>
                                        updateForm(
                                            "advance_amount",
                                            event.target.value
                                        )
                                    }
                                />
                            </label>

                            <label className="sj-field">
                                Expected delivery
                                <input
                                    type="datetime-local"
                                    value={form.expected_delivery_at}
                                    onChange={(event) =>
                                        updateForm(
                                            "expected_delivery_at",
                                            event.target.value
                                        )
                                    }
                                />
                            </label>

                            <label className="sj-field sj-full">
                                Accessories received
                                <input
                                    placeholder="Charger, case, SIM card (comma separated)"
                                    value={form.accessories}
                                    onChange={(event) =>
                                        updateForm(
                                            "accessories",
                                            event.target.value
                                        )
                                    }
                                />
                            </label>
                        </div>

                        <div className="sj-modal-actions">
                            <button
                                type="button"
                                className="sj-secondary-btn"
                                onClick={() => setShowCreate(false)}
                            >
                                Cancel
                            </button>

                            <button
                                type="submit"
                                className="sj-primary-btn"
                                disabled={saving}
                            >
                                {saving ? "Creating..." : "Create service job"}
                            </button>
                        </div>
                    </form>
                </div>
            )}

            {showSlaSettings && (
                <div className="sj-overlay">
                    <div className="sj-modal sj-sla-settings-modal">
                        <div className="sj-modal-header">
                            <div>
                                <span className="sj-eyebrow">BUSINESS CONFIGURATION</span>
                                <h2>SLA targets</h2>
                                <p>Set the target completion time for each job priority.</p>
                            </div>
                            <button className="sj-close" onClick={() => setShowSlaSettings(false)}>×</button>
                        </div>
                        <div className="sj-sla-settings-list">
                            {slaPolicies.map((policy) => (
                                <label className="sj-field" key={policy.priority}>
                                    {policy.priority.charAt(0).toUpperCase() + policy.priority.slice(1)} priority
                                    <div className="sj-sla-hours-input">
                                        <input
                                            type="number"
                                            min="0.25"
                                            max="8760"
                                            step="0.25"
                                            value={policy.target_hours}
                                            onChange={(event) => updateSlaTarget(policy.priority, event.target.value)}
                                        />
                                        <span>hours</span>
                                    </div>
                                    <small>{policy.is_default ? "Using BizPilot default" : "Custom business target"}</small>
                                </label>
                            ))}
                        </div>
                        <div className="sj-modal-actions">
                            <button className="sj-secondary-btn" onClick={() => setShowSlaSettings(false)}>Cancel</button>
                            <button className="sj-primary-btn" onClick={saveSlaSettings} disabled={slaSaving}>
                                {slaSaving ? "Saving..." : "Save SLA targets"}
                            </button>
                        </div>
                    </div>
                </div>
            )}

            {selectedJob && (
                <div className="sj-overlay">
                    <div className="sj-modal sj-detail-modal">
                        <div className="sj-modal-header">
                            <div>
                                <span className="sj-eyebrow">
                                    SERVICE JOB DETAILS
                                </span>
                                <h2>{selectedJob.job_number}</h2>
                                <p>
                                    {selectedJob.device_type}
                                    {selectedJob.brand
                                        ? ` · ${selectedJob.brand}`
                                        : ""}
                                    {selectedJob.model
                                        ? ` · ${selectedJob.model}`
                                        : ""}
                                </p>
                            </div>

                            <button
                                className="sj-close"
                                onClick={() => setSelectedJob(null)}
                            >
                                ×
                            </button>
                        </div>

                        <div className="sj-detail-grid">
                            <div>
                                <span>Customer</span>
                                <strong>
                                    {selectedJob.customer_name || "—"}
                                </strong>
                            </div>

                            <div>
                                <span>Phone</span>
                                <strong>
                                    {selectedJob.customer_phone || "—"}
                                </strong>
                            </div>

<div className="sj-technician-detail">
    <span>Assigned technician</span>

    <strong>
        {selectedJob.technician_name || "Unassigned"}
    </strong>

    <select
        value={selectedJob.assigned_technician_id || ""}
        disabled={saving}
        onChange={(event) =>
            reassignTechnician(
                selectedJob,
                event.target.value
            )
        }
    >
        <option value="">Unassigned</option>

        {technicians.map((technician) => (
            <option
                key={technician.id}
                value={technician.id}
            >
                {technician.full_name}
            </option>
        ))}
    </select>

    <small>
        Changing this assignment updates the technician's job list.
    </small>
</div>

<div className="sj-recommendation-section">
    <button
        type="button"
        className="sj-suggest-btn"
        onClick={() => suggestBestTechnician(selectedJob)}
        disabled={suggestionsLoading || saving}
    >
        {suggestionsLoading
            ? "Finding best technician..."
            : "✦ Suggest best technician"}
    </button>

    {suggestionsLoaded && (
        <div className="sj-recommendations">
            <div className="sj-recommendations-heading">
                <strong>Recommended technicians</strong>
                <span>
                    {technicianSuggestions.length} found
                </span>
            </div>

            {technicianSuggestions.map((technician, index) => (
                <div
                    className="sj-recommendation-card"
                    key={technician.technician_id}
                >
                    <div className="sj-recommendation-top">
                        <span className="sj-recommendation-rank">
                            {index + 1}
                        </span>

                        <strong>{technician.technician_name}</strong>

                        <span className="sj-recommendation-score">
                            {technician.recommendation_score}/100
                        </span>
                    </div>

                    <div className="sj-recommendation-workload">
                        {technician.active_job_count} active job(s)
                    </div>

                    {technician.matched_skills?.length > 0 && (
                        <div className="sj-recommendation-skills">
                            {technician.matched_skills.map((skill) => (
                                <span key={skill}>{skill}</span>
                            ))}
                        </div>
                    )}

                    <ul className="sj-recommendation-reasons">
                        {(technician.recommendation_reasons || []).map(
                            (reason, reasonIndex) => (
                                <li key={`${reasonIndex}-${reason}`}>
                                    {reason}
                                </li>
                            )
                        )}
                    </ul>

                    {technician.distance_km != null && (
                        <small className="sj-recommendation-distance">
                            Approx. {technician.distance_km} km from job
                        </small>
                    )}

                    {technician.is_currently_assigned ? (
                        <button
                            type="button"
                            className="sj-recommendation-assigned"
                            disabled
                        >
                            Currently assigned
                        </button>
                    ) : (
                        <button
                            type="button"
                            className="sj-recommendation-assign"
                            disabled={Boolean(assigningSuggestedTechnician)}
                            onClick={() =>
                                assignSuggestedTechnician(
                                    selectedJob,
                                    technician.technician_id
                                )
                            }
                        >
                            {assigningSuggestedTechnician ===
                            technician.technician_id
                                ? "Assigning..."
                                : "Assign this technician"}
                        </button>
                    )}
                </div>
            ))}
        </div>
    )}
</div>

                            <div>
                                <span>Priority</span>
                                <PriorityBadge
                                    priority={selectedJob.priority}
                                />
                            </div>

                            <div>
                                <span>Estimated cost</span>
                                <strong>
                                    {formatMoney(selectedJob.estimated_cost)}
                                </strong>
                            </div>

                            <div>
                                <span>Advance paid</span>
                                <strong>
                                    {formatMoney(selectedJob.advance_amount)}
                                </strong>
                            </div>

                            <div>
                                <span>Final cost</span>
                                <strong>
                                    {formatMoney(selectedJob.final_cost)}
                                </strong>
                            </div>

                            <div>
                                <span>Expected delivery</span>
                                <strong>
                                    {formatDate(
                                        selectedJob.expected_delivery_at
                                    )}
                                </strong>
                            </div>
                        </div>

                        <section className={`sj-sla-detail sj-sla-${selectedJob.sla_status || "not_configured"}`}>
                            <div className="sj-sla-detail-top">
                                <div>
                                    <span className="sj-eyebrow">SERVICE LEVEL AGREEMENT</span>
                                    <h3>
                                        {selectedJob.sla_status === "overdue" ? "Deadline exceeded" :
                                         selectedJob.sla_status === "completed" ? "SLA closed" :
                                         selectedJob.sla_status === "on_track" ? "Within SLA" : "SLA not configured"}
                                    </h3>
                                </div>
                                <strong className="sj-sla-state">
                                    {selectedJob.sla_status === "overdue" ? "OVERDUE" :
                                     selectedJob.sla_status === "completed" ? "COMPLETED" :
                                     selectedJob.sla_status === "on_track" ? "ON TRACK" : "NOT SET"}
                                </strong>
                            </div>
                            <div className="sj-sla-detail-grid">
                                <div><span>SLA deadline</span><strong>{selectedJob.sla_due_at ? new Date(selectedJob.sla_due_at).toLocaleString("en-IN") : "—"}</strong></div>
                                <div><span>Target duration</span><strong>{formatSlaDuration(selectedJob.sla_target_minutes)}</strong></div>
                                <div><span>Time remaining</span><strong>{selectedJob.sla_status === "overdue" ? `${formatSlaDuration(selectedJob.sla_overdue_minutes)} overdue` : selectedJob.sla_status === "completed" ? "Closed" : formatSlaDuration(selectedJob.sla_remaining_minutes)}</strong></div>
                            </div>
                            <p>Changing the job priority recalculates its SLA deadline. Customer expected delivery remains a separate date.</p>
                        </section>

                        <div className="sj-description">
                            <span>Reported issue</span>
                            <p>{selectedJob.reported_issue || "—"}</p>
                        </div>

                        <div className="sj-description">
                            <span>Diagnosis</span>
                            <p>{selectedJob.diagnosis || "Not updated yet"}</p>
                        </div>

                        <div className="sj-description">
                            <span>Repair notes</span>
                            <p>
                                {selectedJob.repair_notes || "No repair notes yet"}
                            </p>
                        </div>

<JobChecklistPanel jobId={selectedJob.id} />

<JobCostingPanel jobId={selectedJob.id} />

                        {selectedJob.service_mode === "on_site" && (
                            <div className="sj-description sj-visit-summary">
                                <span>On-site visit</span>
                                <p><strong>Address:</strong> {selectedJob.service_address || "Not provided"}</p>
                                {selectedJob.service_latitude != null && selectedJob.service_longitude != null && (
                                    <p><strong>Map:</strong> <a href={`https://www.openstreetmap.org/?mlat=${selectedJob.service_latitude}&mlon=${selectedJob.service_longitude}#map=17/${selectedJob.service_latitude}/${selectedJob.service_longitude}`} target="_blank" rel="noreferrer">Open customer location ↗</a></p>
                                )}
                                <p><strong>Scheduled:</strong> {selectedJob.scheduled_visit_at
                                    ? new Date(selectedJob.scheduled_visit_at).toLocaleString("en-IN")
                                    : "Not scheduled"}</p>
                                <p><strong>Visit progress:</strong> {(selectedJob.visit_status || "not_scheduled").replaceAll("_", " ")}</p>
                            </div>
                        )}

                        <div className="sj-status-editor">
                            <label>
                                Update job status
                                <select
                                    value={selectedJob.status}
                                    disabled={saving}
                                    onChange={(event) =>
                                        changeStatus(
                                            selectedJob,
                                            event.target.value
                                        )
                                    }
                                >
                                    {STATUSES.map((status) => (
                                        <option
                                            key={status}
                                            value={status}
                                        >
                                            {STATUS_LABELS[status]}
                                        </option>
                                    ))}
                                </select>
                            </label>
                            <StatusBadge status={selectedJob.status} />
                        </div>

                        <div className="sj-history">
                            <h3>Status history</h3>

                            {history.length === 0 ? (
                                <p>No status history available.</p>
                            ) : (
                                history.map((item) => (
                                    <div
                                        className="sj-history-item"
                                        key={item.id}
                                    >
                                        <span className="sj-history-dot" />
                                        <div>
                                            <strong>
                                                {item.old_status
                                                    ? STATUS_LABELS[
                                                          item.old_status
                                                      ] + " → "
                                                    : ""}
                                                {STATUS_LABELS[
                                                    item.new_status
                                                ] || item.new_status}
                                            </strong>
                                            {item.notes && (
                                                <p>{item.notes}</p>
                                            )}
                                            <small>
                                                {formatDate(item.created_at)}
                                            </small>
                                        </div>
                                    </div>
                                ))
                            )}
                        </div>

                        <div className="sj-modal-actions">
                            <button
                                className="sj-secondary-btn"
                                onClick={() => setSelectedJob(null)}
                            >
                                Close
                            </button>
                        </div>
                    </div>
                </div>
            )}
        </div>
    );
}
