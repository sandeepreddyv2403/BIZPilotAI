
import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
    fetchServiceJobs,
    fetchJobTechnicians,
    scheduleOnSiteVisit,
    fetchOnSiteVisitHistory,
} from "../api/serviceJobApi";
import "./OnSiteVisitsPage.css";

const VISIT_LABELS = {
    not_scheduled: "Not scheduled",
    scheduled: "Scheduled",
    en_route: "En route",
    arrived: "Arrived",
    work_started: "Work started",
    work_completed: "Work completed",
};

function formatDateTime(value) {
    if (!value) return "Not scheduled";
    const date = new Date(value);
    return Number.isNaN(date.getTime())
        ? "Not scheduled"
        : date.toLocaleString("en-IN", {
            day: "2-digit",
            month: "short",
            year: "numeric",
            hour: "2-digit",
            minute: "2-digit",
        });
}

function toLocalInput(value) {
    if (!value) return "";
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return "";
    const local = new Date(date.getTime() - date.getTimezoneOffset() * 60000);
    return local.toISOString().slice(0, 16);
}

function VisitBadge({ status }) {
    return (
        <span className={`ov-badge ov-${status || "not_scheduled"}`}>
            {VISIT_LABELS[status] || status || "Not scheduled"}
        </span>
    );
}

export default function OnSiteVisitsPage() {
    const [jobs, setJobs] = useState([]);
    const [technicians, setTechnicians] = useState([]);
    const [loading, setLoading] = useState(true);
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState("");
    const [success, setSuccess] = useState("");
    const [search, setSearch] = useState("");
    const [filter, setFilter] = useState("all");
    const [editingJob, setEditingJob] = useState(null);
    const [historyJob, setHistoryJob] = useState(null);
    const [history, setHistory] = useState([]);
    const [form, setForm] = useState({
        scheduled_visit_at: "",
        service_address: "",
        technician_id: "",
    });

    const loadData = useCallback(async () => {
        setLoading(true);
        setError("");
        try {
            const [result, technicianList] = await Promise.all([
                fetchServiceJobs({ page: 1, perPage: 100 }),
                fetchJobTechnicians(),
            ]);
            setJobs((result.jobs || []).filter(
                (job) => job.service_mode === "on_site"
            ));
            setTechnicians(technicianList || []);
        } catch (err) {
            setError(err.message || "Unable to load on-site visits");
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        loadData();
    }, [loadData]);

    const filteredJobs = useMemo(() => {
        const term = search.trim().toLowerCase();
        return jobs.filter((job) => {
            const status = job.visit_status || "not_scheduled";
            const matchesStatus = filter === "all" || status === filter;
            const matchesSearch = !term || [
                job.job_number,
                job.customer_name,
                job.customer_phone,
                job.device_type,
                job.brand,
                job.technician_name,
            ].some((value) => String(value || "").toLowerCase().includes(term));
            return matchesStatus && matchesSearch;
        });
    }, [jobs, search, filter]);

    const counts = useMemo(() => ({
        total: jobs.length,
        scheduled: jobs.filter((job) => ["scheduled", "en_route"].includes(job.visit_status)).length,
        inProgress: jobs.filter((job) => ["arrived", "work_started"].includes(job.visit_status)).length,
        completed: jobs.filter((job) => job.visit_status === "work_completed").length,
    }), [jobs]);

    function openSchedule(job) {
        setError("");
        setEditingJob(job);
        setForm({
            scheduled_visit_at: toLocalInput(job.scheduled_visit_at),
            service_address: job.service_address || "",
            technician_id: job.assigned_technician_id || "",
        });
    }

    async function saveSchedule(event) {
        event.preventDefault();
        if (!editingJob) return;

        setSaving(true);
        setError("");
        setSuccess("");

        try {
            if (!form.scheduled_visit_at) {
                throw new Error("Please select the visit date and time.");
            }
            if (!form.service_address.trim()) {
                throw new Error("Please enter the customer service address.");
            }

            await scheduleOnSiteVisit(editingJob.id, {
                scheduled_visit_at: new Date(form.scheduled_visit_at).toISOString(),
                service_address: form.service_address.trim(),
                technician_id: form.technician_id || null,
            });

            setEditingJob(null);
            setSuccess(`Visit scheduled for ${editingJob.job_number}.`);
            await loadData();
        } catch (err) {
            setError(err.message || "Unable to schedule this visit");
        } finally {
            setSaving(false);
        }
    }

    async function openHistory(job) {
        setError("");
        setHistoryJob(job);
        setHistory([]);
        try {
            const items = await fetchOnSiteVisitHistory(job.id);
            setHistory(items);
        } catch (err) {
            setHistoryJob(null);
            setError(err.message || "Unable to load visit history");
        }
    }

    return (
        <div className="ov-page">
            <div className="ov-heading">
                <div>
                    <span className="ov-eyebrow">FIELD SERVICE OPERATIONS</span>
                    <h1>On-site visits</h1>
                    <p>Schedule customer visits, assign technicians and follow visit progress.</p>
                </div>
                <button className="ov-refresh" type="button" onClick={loadData} disabled={loading}>
                    ↻ Refresh
                </button>
            </div>

            {error && <div className="ov-alert ov-error">{error}<button onClick={() => setError("")}>×</button></div>}
            {success && <div className="ov-alert ov-success">{success}<button onClick={() => setSuccess("")}>×</button></div>}

            <div className="ov-metrics">
                <div className="ov-metric"><span>Total on-site jobs</span><strong>{counts.total}</strong><small>All on-site service jobs</small></div>
                <div className="ov-metric"><span>Scheduled / en route</span><strong>{counts.scheduled}</strong><small>Upcoming customer visits</small></div>
                <div className="ov-metric"><span>In progress</span><strong>{counts.inProgress}</strong><small>Technician at customer location</small></div>
                <div className="ov-metric"><span>Work completed</span><strong>{counts.completed}</strong><small>Awaiting job review or closure</small></div>
            </div>

            <section className="ov-panel">
                <div className="ov-toolbar">
                    <div>
                        <h2>Customer visits</h2>
                        <p>Only jobs configured for on-site service are shown here.</p>
                    </div>
                    <div className="ov-filters">
                        <input
                            type="search"
                            placeholder="Search job, customer, device..."
                            value={search}
                            onChange={(event) => setSearch(event.target.value)}
                        />
                        <select value={filter} onChange={(event) => setFilter(event.target.value)}>
                            <option value="all">All visit statuses</option>
                            {Object.entries(VISIT_LABELS).map(([value, label]) => (
                                <option key={value} value={value}>{label}</option>
                            ))}
                        </select>
                    </div>
                </div>

                <div className="ov-table-wrap">
                    <table className="ov-table">
                        <thead>
                            <tr>
                                <th>JOB / DEVICE</th>
                                <th>CUSTOMER</th>
                                <th>VISIT SCHEDULE</th>
                                <th>TECHNICIAN</th>
                                <th>VISIT STATUS</th>
                                <th>ACTION</th>
                            </tr>
                        </thead>
                        <tbody>
                            {loading ? (
                                <tr><td colSpan="6" className="ov-empty">Loading on-site visits...</td></tr>
                            ) : filteredJobs.length === 0 ? (
                                <tr>
                                    <td colSpan="6" className="ov-empty">
                                        <strong>No on-site visits found</strong>
                                        <p>Create a service job with service mode set to On-site to see it here.</p>
                                    </td>
                                </tr>
                            ) : filteredJobs.map((job) => (
                                <tr key={job.id}>
                                    <td>
                                        <strong>{job.job_number}</strong>
                                        <small>{[job.device_type, job.brand, job.model].filter(Boolean).join(" · ") || "Service job"}</small>
                                    </td>
                                    <td>
                                        <strong>{job.customer_name || "—"}</strong>
                                        <small>{job.customer_phone || "—"}</small>
                                    </td>
                                    <td>
                                        <strong>{formatDateTime(job.scheduled_visit_at)}</strong>
                                        <small className="ov-address" title={job.service_address}>{job.service_address || "Address not provided"}</small>
                                    </td>
                                    <td>{job.technician_name || <span className="ov-unassigned">Unassigned</span>}</td>
                                    <td><VisitBadge status={job.visit_status} /></td>
                                    <td>
                                        <div className="ov-row-actions">
                                            <button type="button" onClick={() => openSchedule(job)}>
                                                {job.scheduled_visit_at ? "Reschedule" : "Schedule"}
                                            </button>
                                            <button type="button" className="ov-light-action" onClick={() => openHistory(job)}>History</button>
                                        </div>
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            </section>

            {editingJob && (
                <div className="ov-overlay" onMouseDown={(event) => {
                    if (event.target === event.currentTarget && !saving) setEditingJob(null);
                }}>
                    <form className="ov-modal" onSubmit={saveSchedule}>
                        <div className="ov-modal-heading">
                            <div>
                                <span className="ov-eyebrow">VISIT PLANNING · {editingJob.job_number}</span>
                                <h2>{editingJob.scheduled_visit_at ? "Reschedule visit" : "Schedule customer visit"}</h2>
                                <p>{editingJob.customer_name || "Customer"} · {[editingJob.device_type, editingJob.brand].filter(Boolean).join(" ")}</p>
                            </div>
                            <button type="button" className="ov-close" onClick={() => setEditingJob(null)}>×</button>
                        </div>

                        <label className="ov-field">
                            Customer location *
                            <textarea
                                required
                                rows="3"
                                maxLength="2000"
                                value={form.service_address}
                                onChange={(event) => setForm((old) => ({ ...old, service_address: event.target.value }))}
                                placeholder="Full customer address"
                            />
                        </label>

                        <label className="ov-field">
                            Visit date and time *
                            <input
                                required
                                type="datetime-local"
                                value={form.scheduled_visit_at}
                                onChange={(event) => setForm((old) => ({ ...old, scheduled_visit_at: event.target.value }))}
                            />
                        </label>

                        <label className="ov-field">
                            Assign technician
                            <select
                                value={form.technician_id}
                                onChange={(event) => setForm((old) => ({ ...old, technician_id: event.target.value }))}
                            >
                                <option value="">Unassigned</option>
                                {technicians.map((technician) => (
                                    <option key={technician.id} value={technician.id}>
                                        {technician.full_name}{technician.phone ? ` · ${technician.phone}` : ""}
                                    </option>
                                ))}
                            </select>
                        </label>

                        <div className="ov-modal-actions">
                            <button type="button" className="ov-cancel" onClick={() => setEditingJob(null)} disabled={saving}>Cancel</button>
                            <button type="submit" className="ov-submit" disabled={saving}>{saving ? "Saving..." : "Save visit"}</button>
                        </div>
                    </form>
                </div>
            )}

            {historyJob && (
                <div className="ov-overlay" onMouseDown={(event) => {
                    if (event.target === event.currentTarget) setHistoryJob(null);
                }}>
                    <section className="ov-modal ov-history-modal">
                        <div className="ov-modal-heading">
                            <div>
                                <span className="ov-eyebrow">VISIT ACTIVITY · {historyJob.job_number}</span>
                                <h2>Visit history</h2>
                                <p>{historyJob.customer_name || "Customer"} · {historyJob.device_type || "Service job"}</p>
                            </div>
                            <button type="button" className="ov-close" onClick={() => setHistoryJob(null)}>×</button>
                        </div>
                        {history.length === 0 ? (
                            <div className="ov-history-empty">No visit updates have been recorded yet.</div>
                        ) : (
                            <div className="ov-timeline">
                                {history.map((item) => (
                                    <div className="ov-timeline-item" key={item.id}>
                                        <span className="ov-timeline-dot" />
                                        <div>
                                            <strong>{VISIT_LABELS[item.new_status] || item.new_status}</strong>
                                            {item.notes && <p>{item.notes}</p>}
                                            <small>{formatDateTime(item.created_at)}</small>
                                        </div>
                                    </div>
                                ))}
                            </div>
                        )}
                    </section>
                </div>
            )}
        </div>
    );
}
