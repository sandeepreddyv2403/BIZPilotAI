import React, { useCallback, useEffect, useState } from "react";
import "./TechnicianExpenseApprovalsPage.css";

const API_URL = "http://127.0.0.1:5001/api/v1";

async function apiRequest(path, options = {}) {
    const token = sessionStorage.getItem("bizpilot_access_token");
    const response = await fetch(`${API_URL}${path}`, {
        ...options,
        headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${token}`,
            ...(options.headers || {}),
        },
    });
    const body = await response.json().catch(() => ({}));
    if (!response.ok || body.success === false) {
        throw new Error(body.message || `Request failed (${response.status})`);
    }
    return body.data;
}

const money = value => new Intl.NumberFormat("en-IN", {
    style: "currency", currency: "INR", maximumFractionDigits: 2,
}).format(Number(value || 0));

export default function TechnicianExpenseApprovalsPage() {
    const [status, setStatus] = useState("pending");
    const [rows, setRows] = useState([]);
    const [loading, setLoading] = useState(true);
    const [busyId, setBusyId] = useState(null);
    const [error, setError] = useState("");
    const [notice, setNotice] = useState("");

    const load = useCallback(async () => {
        setLoading(true);
        setError("");
        try {
            const result = await apiRequest(`/expense-submissions/business?status=${status}`);
            setRows(Array.isArray(result) ? result : []);
        } catch (e) {
            setError(e.message || "Unable to load expense submissions");
        } finally {
            setLoading(false);
        }
    }, [status]);

    useEffect(() => { load(); }, [load]);

    async function review(row, decision) {
        let review_notes = "";
        if (decision === "reject") {
            review_notes = window.prompt("Enter a reason for rejecting this expense:");
            if (review_notes === null) return;
            if (!review_notes.trim()) {
                setError("A rejection reason is required.");
                return;
            }
        } else {
            review_notes = window.prompt("Optional approval note:") || "";
        }

        setBusyId(row.id);
        setError("");
        setNotice("");
        try {
            await apiRequest(`/expense-submissions/${encodeURIComponent(row.id)}/review`, {
                method: "PATCH",
                body: JSON.stringify({ decision, review_notes }),
            });
            setNotice(decision === "approve"
                ? "Expense approved and added to official job costing."
                : "Expense rejected. Official job costs were not changed.");
            await load();
        } catch (e) {
            setError(e.message || "Unable to review expense");
        } finally {
            setBusyId(null);
        }
    }

    const pendingCount = rows.filter(row => row.status === "pending").length;

    return (
        <section className="tea-page">
            <div className="tea-heading">
                <div>
                    <span className="tea-eyebrow">FINANCE / OPERATIONS</span>
                    <h2>Technician expense approvals</h2>
                    <p>Review expenses submitted by technicians before they enter official job costing.</p>
                </div>
                <button type="button" className="tea-refresh" onClick={load} disabled={loading}>Refresh</button>
            </div>

            <div className="tea-filters">
                {["pending", "approved", "rejected", "all"].map(value => (
                    <button key={value} type="button" className={status === value ? "active" : ""}
                        onClick={() => setStatus(value)}>
                        {value.charAt(0).toUpperCase() + value.slice(1)}
                    </button>
                ))}
            </div>

            {error && <div className="tea-alert error">{error}</div>}
            {notice && <div className="tea-alert success">{notice}</div>}

            <div className="tea-summary">
                <div><span>Displayed submissions</span><strong>{rows.length}</strong></div>
                <div><span>Pending in current view</span><strong>{pendingCount}</strong></div>
                <div><span>Pending amount in current view</span><strong>{money(rows.filter(x => x.status === "pending").reduce((sum, x) => sum + Number(x.total_cost || 0), 0))}</strong></div>
            </div>

            {loading ? <div className="tea-empty">Loading expense submissions…</div> :
                rows.length === 0 ? <div className="tea-empty">No {status === "all" ? "" : status + " "}expense submissions found.</div> :
                <div className="tea-list">
                    {rows.map(row => (
                        <article className="tea-card" key={row.id}>
                            <div className="tea-card-top">
                                <div>
                                    <span className="tea-job">{row.job_number || "Service job"} · {row.device_type || ""}</span>
                                    <h3>{row.description}</h3>
                                    <p>Submitted by {row.technician_name || "Technician"} · {row.created_at ? new Date(row.created_at).toLocaleString("en-IN") : "—"}</p>
                                </div>
                                <span className={`tea-status ${row.status}`}>{row.status}</span>
                            </div>
                            <div className="tea-data-grid">
                                <div><span>Category</span><strong>{row.category}</strong></div>
                                <div><span>Quantity</span><strong>{row.quantity}</strong></div>
                                <div><span>Unit cost</span><strong>{money(row.unit_cost)}</strong></div>
                                <div><span>Submitted total</span><strong>{money(row.total_cost)}</strong></div>
                            </div>
                            {row.notes && <p className="tea-notes"><strong>Technician notes:</strong> {row.notes}</p>}
                            {row.receipt_reference && <p className="tea-notes"><strong>Receipt reference:</strong> {row.receipt_reference}</p>}
                            {row.review_notes && <p className="tea-notes"><strong>Review notes:</strong> {row.review_notes}</p>}
                            {row.status === "pending" && (
                                <div className="tea-actions">
                                    <button type="button" className="reject" disabled={busyId === row.id} onClick={() => review(row, "reject")}>Reject</button>
                                    <button type="button" className="approve" disabled={busyId === row.id} onClick={() => review(row, "approve")}>{busyId === row.id ? "Processing…" : "Approve & add to job costs"}</button>
                                </div>
                            )}
                        </article>
                    ))}
                </div>
            }
        </section>
    );
}
