
import React, { useCallback, useEffect, useState } from "react";
import "./TechnicianExpenseSubmissionPanel.css";

const API_URL = "http://127.0.0.1:5001/api/v1";

const EMPTY_FORM = {
    category: "parts",
    description: "",
    quantity: "1",
    unit_cost: "",
    notes: "",
    receipt_reference: "",
};

function money(value) {
    return new Intl.NumberFormat("en-IN", {
        style: "currency",
        currency: "INR",
        maximumFractionDigits: 2,
    }).format(Number(value || 0));
}

function formatDate(value) {
    if (!value) return "—";

    const date = new Date(value);

    if (Number.isNaN(date.getTime())) return value;

    return date.toLocaleString("en-IN", {
        day: "2-digit",
        month: "short",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
    });
}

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

    const result = await response.json().catch(() => ({}));

    if (!response.ok || result.success === false) {
        throw new Error(
            result.message || `Request failed (${response.status})`
        );
    }

    return result.data;
}

export default function TechnicianExpenseSubmissionPanel({ jobId }) {
    const [form, setForm] = useState(EMPTY_FORM);
    const [submissions, setSubmissions] = useState([]);

    const [loading, setLoading] = useState(true);
    const [saving, setSaving] = useState(false);

    const [error, setError] = useState("");
    const [success, setSuccess] = useState("");

    const loadSubmissions = useCallback(async () => {
        if (!jobId) return;

        setLoading(true);
        setError("");

        try {
            const result = await apiRequest(
                "/expense-submissions/mine"
            );

            const rows = Array.isArray(result) ? result : [];

            setSubmissions(
                rows.filter(
                    item => item.service_job_id === jobId
                )
            );
        } catch (err) {
            setError(
                err.message || "Unable to load expense submissions"
            );
        } finally {
            setLoading(false);
        }
    }, [jobId]);

    useEffect(() => {
        loadSubmissions();
    }, [loadSubmissions]);

    function changeField(event) {
        const { name, value } = event.target;

        setForm(current => ({
            ...current,
            [name]: value,
        }));
    }

    const quantity = Number(form.quantity);
    const unitCost = Number(form.unit_cost);

    const lineTotal =
        Number.isFinite(quantity) &&
        Number.isFinite(unitCost) &&
        quantity > 0 &&
        unitCost >= 0
            ? quantity * unitCost
            : 0;

    async function submitExpense(event) {
        event.preventDefault();

        setError("");
        setSuccess("");

        if (!form.description.trim()) {
            setError("Please enter an expense description.");
            return;
        }

        if (!Number.isFinite(quantity) || quantity <= 0) {
            setError("Quantity must be greater than zero.");
            return;
        }

        if (!Number.isFinite(unitCost) || unitCost < 0) {
            setError("Unit cost cannot be negative.");
            return;
        }

        if (form.notes.length > 1000) {
            setError("Notes cannot exceed 1000 characters.");
            return;
        }

        if (form.receipt_reference.length > 500) {
            setError("Receipt reference cannot exceed 500 characters.");
            return;
        }

        setSaving(true);

        try {
            await apiRequest(
                `/expense-submissions/jobs/${encodeURIComponent(jobId)}`,
                {
                    method: "POST",
                    body: JSON.stringify({
                        category: form.category,
                        description: form.description.trim(),
                        quantity,
                        unit_cost: unitCost,
                        notes: form.notes.trim(),
                        receipt_reference: form.receipt_reference.trim(),
                    }),
                }
            );

            setForm(EMPTY_FORM);
            setSuccess(
                "Expense submitted successfully for owner approval."
            );

            await loadSubmissions();
        } catch (err) {
            setError(
                err.message || "Unable to submit expense"
            );
        } finally {
            setSaving(false);
        }
    }

    function statusLabel(status) {
        return String(status || "pending")
            .replaceAll("_", " ")
            .replace(/\b\w/g, letter => letter.toUpperCase());
    }

    return (
        <section className="tes-panel">

            <div className="tes-heading">
                <div>
                    <span className="tes-eyebrow">
                        EXPENSE MANAGEMENT
                    </span>

                    <h3>Submit an expense</h3>

                    <p>
                        Record repair expenses and send them to your
                        owner or manager for approval.
                    </p>
                </div>

                <button
                    type="button"
                    className="tes-refresh"
                    onClick={loadSubmissions}
                    disabled={loading}
                >
                    ↻ Refresh
                </button>
            </div>

            {error && (
                <div className="tes-error" role="alert">
                    {error}
                </div>
            )}

            {success && (
                <div className="tes-success" role="status">
                    {success}
                </div>
            )}

            <form
                className="tes-form"
                onSubmit={submitExpense}
            >
                <h4>New expense submission</h4>

                <div className="tes-form-grid">

                    <label>
                        Expense type

                        <select
                            name="category"
                            value={form.category}
                            onChange={changeField}
                        >
                            <option value="parts">
                                Parts / materials
                            </option>

                            <option value="labour">
                                Labour
                            </option>

                            <option value="other">
                                Other
                            </option>
                        </select>
                    </label>

                    <label>
                        Description

                        <input
                            name="description"
                            value={form.description}
                            onChange={changeField}
                            maxLength={240}
                            placeholder="e.g. Display replacement"
                            required
                        />
                    </label>

                    <label>
                        Quantity

                        <input
                            name="quantity"
                            type="number"
                            min="0.01"
                            step="0.01"
                            value={form.quantity}
                            onChange={changeField}
                            required
                        />
                    </label>

                    <label>
                        Unit cost (₹)

                        <input
                            name="unit_cost"
                            type="number"
                            min="0"
                            step="0.01"
                            value={form.unit_cost}
                            onChange={changeField}
                            required
                        />
                    </label>

                </div>

                <label className="tes-full-field">
                    Notes (optional)

                    <textarea
                        name="notes"
                        value={form.notes}
                        onChange={changeField}
                        maxLength={1000}
                        rows={2}
                        placeholder="Supplier details, work performed or expense explanation..."
                    />
                </label>

                <label className="tes-full-field">
                    Receipt reference (optional)

                    <input
                        name="receipt_reference"
                        value={form.receipt_reference}
                        onChange={changeField}
                        maxLength={500}
                        placeholder="Receipt number or reference"
                    />
                </label>

                <div className="tes-form-footer">
                    <div>
                        <small>Submission total</small>
                        <strong>{money(lineTotal)}</strong>
                    </div>

                    <button
                        type="submit"
                        disabled={saving}
                    >
                        {saving
                            ? "Submitting..."
                            : "Submit for approval"}
                    </button>
                </div>
            </form>

            <div className="tes-list-heading">
                <h4>My expense submissions</h4>

                <span>
                    {submissions.length} submission(s)
                </span>
            </div>

            {loading ? (
                <p className="tes-muted">
                    Loading submissions...
                </p>
            ) : submissions.length === 0 ? (
                <div className="tes-empty">
                    <h4>No expense submissions yet</h4>
                    <p>
                        Expenses you submit for this job will
                        appear here.
                    </p>
                </div>
            ) : (
                <div className="tes-list">
                    {submissions.map(item => (
                        <article
                            className="tes-item"
                            key={item.id}
                        >
                            <div className="tes-item-top">
                                <div>
                                    <strong>
                                        {item.description}
                                    </strong>

                                    <small>
                                        {item.category} ·{" "}
                                        {formatDate(item.created_at)}
                                    </small>
                                </div>

                                <span
                                    className={`tes-status tes-${item.status}`}
                                >
                                    {statusLabel(item.status)}
                                </span>
                            </div>

                            <div className="tes-item-details">
                                <span>
                                    Quantity: <strong>{item.quantity}</strong>
                                </span>

                                <span>
                                    Unit cost: <strong>{money(item.unit_cost)}</strong>
                                </span>

                                <span>
                                    Total: <strong>{money(item.total_cost)}</strong>
                                </span>
                            </div>

                            {item.notes && (
                                <p className="tes-item-note">
                                    {item.notes}
                                </p>
                            )}

                            {item.receipt_reference && (
                                <p className="tes-item-note">
                                    Receipt reference: {item.receipt_reference}
                                </p>
                            )}

                            {item.review_notes && (
                                <div className="tes-review-note">
                                    <strong>Manager review</strong>
                                    <p>{item.review_notes}</p>
                                </div>
                            )}
                        </article>
                    ))}
                </div>
            )}

        </section>
    );
}
