import React, { useCallback, useEffect, useMemo, useState } from "react";
import "./JobCostingPanel.css";

const API_URL = "http://127.0.0.1:5001/api/v1";

function money(value) {
    return new Intl.NumberFormat("en-IN", {
        style: "currency", currency: "INR", maximumFractionDigits: 2,
    }).format(Number(value || 0));
}

async function request(path, options = {}) {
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
        throw new Error(result.message || `Request failed (${response.status})`);
    }
    return result.data;
}

const EMPTY_FORM = { category: "parts", description: "", quantity: "1", unit_cost: "", notes: "" };

export default function JobCostingPanel({ jobId, role = "owner" }) {
    const isTechnician = role === "technician";
    const canManageCosts = !isTechnician;
    const [data, setData] = useState({ entries: [], summary: {} });
    const [form, setForm] = useState(EMPTY_FORM);
    const [editingId, setEditingId] = useState(null);
    const [loading, setLoading] = useState(true);
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState("");

    const load = useCallback(async () => {
        if (!jobId) return;
        setLoading(true);
        setError("");
        try {
            const result = await request(`/service-jobs/${encodeURIComponent(jobId)}/costs`);
            setData(result || { entries: [], summary: {} });
        } catch (err) {
            setError(err.message || "Unable to load job costing");
        } finally {
            setLoading(false);
        }
    }, [jobId]);

    useEffect(() => { load(); }, [load]);

    const summary = data.summary || {};
    const previewTotal = useMemo(() => {
    const quantity = Number(form.quantity);
    const unitCost = Number(form.unit_cost);

    if (
        !Number.isFinite(quantity) ||
        !Number.isFinite(unitCost) ||
        quantity < 0 ||
        unitCost < 0
    ) {
        return 0;
    }

    return quantity * unitCost;
}, [form.quantity, form.unit_cost]);

    function changeField(event) {
        setForm((current) => ({ ...current, [event.target.name]: event.target.value }));
    }

    function startEdit(item) {
        setEditingId(item.id);
        setForm({
            category: item.category, description: item.description,
            quantity: String(item.quantity), unit_cost: String(item.unit_cost), notes: item.notes || "",
        });
    }

    function resetForm() {
        setEditingId(null);
        setForm(EMPTY_FORM);
    }
// const quantity = Number(form.quantity);
// const unitCost = Number(form.unit_cost);

// if (!Number.isFinite(quantity) || quantity <= 0) {
//     setError("Quantity must be greater than zero.");
//     return;
// }

// if (!Number.isFinite(unitCost) || unitCost < 0) {
//     setError("Unit cost cannot be negative.");
//     return;
// }

// if (!form.description.trim()) {
//     setError("Please enter an expense description.");
//     return;
// }

async function submit(event) {
    event.preventDefault();

    const quantity = Number(form.quantity);
    const unitCost = Number(form.unit_cost);

    // Frontend validation
    if (!Number.isFinite(quantity) || quantity <= 0) {
        setError("Quantity must be greater than zero.");
        return;
    }

    if (!Number.isFinite(unitCost) || unitCost < 0) {
        setError("Unit cost cannot be negative.");
        return;
    }

    if (!form.description.trim()) {
        setError("Please enter an expense description.");
        return;
    }

    setSaving(true);
    setError("");

    try {
        const path = `/service-jobs/${encodeURIComponent(jobId)}/costs${
            editingId ? `/${encodeURIComponent(editingId)}` : ""
        }`;

        const result = await request(path, {
            method: editingId ? "PATCH" : "POST",
            body: JSON.stringify({
                ...form,
                quantity,
                unit_cost: unitCost,
            }),
        });

        setData(result);
        resetForm();

    } catch (err) {
        setError(err.message || "Unable to save cost entry");
    } finally {
        setSaving(false);
    }
}


    async function removeEntry(entryId) {
        if (!window.confirm("Delete this cost entry?")) return;
        setSaving(true);
        setError("");
        try {
            const result = await request(`/service-jobs/${encodeURIComponent(jobId)}/costs/${encodeURIComponent(entryId)}`, { method: "DELETE" });
            setData(result);
            if (editingId === entryId) resetForm();
        } catch (err) {
            setError(err.message || "Unable to delete cost entry");
        } finally {
            setSaving(false);
        }
    }

    return (
        <section className="jc-panel">
            <div className="jc-heading">
                <div>
                    <span className="jc-eyebrow">FINANCIALS</span>
                    <h3>Job costing</h3>
                    <p>Track parts, labour and other expenses for this repair.</p>
                </div>
                <button type="button" className="jc-refresh" onClick={load} disabled={loading}>Refresh</button>
            </div>

            {error && <div className="jc-error" role="alert">{error}</div>}

{!isTechnician && (
    <div className="jc-summary-grid">
        <div>
            <span>Parts</span>
            <strong>{money(summary.parts_cost)}</strong>
        </div>

        <div>
            <span>Labour</span>
            <strong>{money(summary.labour_cost)}</strong>
        </div>

        <div>
            <span>Other</span>
            <strong>{money(summary.other_cost)}</strong>
        </div>

        <div>
            <span>Total expenses</span>
            <strong>{money(summary.total_expenses)}</strong>
        </div>

        <div>
            <span>Estimated / final revenue</span>
            <strong>
                {money(
                    summary.revenue_basis === "final_cost"
                        ? summary.final_cost
                        : summary.estimated_cost
                )}
            </strong>
            <small>
                {summary.revenue_basis === "final_cost"
                    ? "Final cost"
                    : "Estimated cost used until final cost is entered"}
            </small>
        </div>

        <div className={
            Number(summary.projected_profit || 0) >= 0
                ? "jc-profit"
                : "jc-loss"
        }>
            <span>Projected profit</span>
            <strong>{money(summary.projected_profit)}</strong>
        </div>

        <div>
            <span>Advance paid</span>
            <strong>{money(summary.advance_amount)}</strong>
        </div>

        <div>
            <span>Balance due</span>
            <strong>{money(summary.balance_due)}</strong>
            <small>Based on final cost less advance</small>
        </div>
    </div>
)}
            {canManageCosts && (
            <form className="jc-form" onSubmit={submit}>
                <h4>{editingId ? "Edit expense" : "Add expense"}</h4>
                <div className="jc-form-grid">
                    <label>Expense type<select name="category" value={form.category} onChange={changeField}><option value="parts">Parts / materials</option><option value="labour">Labour</option><option value="other">Other</option></select></label>
                    <label>Description<input name="description" value={form.description} onChange={changeField} maxLength={240} placeholder="e.g. Display replacement" required /></label>
                    <label>Quantity<input name="quantity" type="number" min="0.01" step="0.01" value={form.quantity} onChange={changeField} required /></label>
                    <label>Unit cost (₹)<input name="unit_cost" type="number" min="0" step="0.01" value={form.unit_cost} onChange={changeField} required /></label>
                </div>
                <label className="jc-notes-label">Notes (optional)<input name="notes" value={form.notes} onChange={changeField} maxLength={1000} placeholder="Supplier, part details or work notes" /></label>
                <div className="jc-form-footer"><span>Line total: <strong>{money(previewTotal)}</strong></span><div>{editingId && <button type="button" className="jc-secondary" onClick={resetForm}>Cancel</button>}<button type="submit" disabled={saving}>{saving ? "Saving…" : editingId ? "Update expense" : "Add expense"}</button></div></div>
            </form>
            )}

            <div className="jc-list-heading"><h4>Recorded expenses</h4><span>{data.entries?.length || 0} item(s)</span></div>
            {loading ? <p className="jc-muted">Loading cost entries…</p> : !data.entries?.length ? <p className="jc-empty">No expenses recorded for this job yet.</p> : (
                <div className="jc-table-wrap"><table className="jc-table"><thead><tr><th>Type</th><th>Description</th><th>Qty</th><th>Unit cost</th><th>Total</th>{canManageCosts && <th>Actions</th>}</tr></thead><tbody>
                    {data.entries.map((item) => <tr key={item.id}><td><span className={`jc-category jc-${item.category}`}>{item.category}</span></td><td><strong>{item.description}</strong>{item.notes && <small>{item.notes}</small>}</td><td>{item.quantity}</td><td>{money(item.unit_cost)}</td><td><strong>{money(item.total_cost)}</strong></td>{canManageCosts && (
    <td>
        <button
            type="button"
            className="jc-text-action"
            onClick={() => startEdit(item)}
            disabled={saving}
        >
            Edit
        </button>

        <button
            type="button"
            className="jc-text-action jc-danger"
            onClick={() => removeEntry(item.id)}
            disabled={saving}
        >
            Delete
        </button>
    </td>
)}</tr>)}
                </tbody></table></div>
            )}
           {!isTechnician && (
    <p className="jc-footnote">
        Projected profit = estimated cost (or final cost when entered)
        minus recorded expenses. This is an operational estimate,
        not a tax or accounting statement.
    </p>
)}
        </section>
    );
}
