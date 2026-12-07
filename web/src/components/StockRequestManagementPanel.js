import React, { useCallback, useEffect, useState } from "react";
import {
    fetchBusinessStockRequests,
    reviewStockRequest,
    issueStockRequest,
} from "../api/inventoryApi";
import "./StockRequestManagementPanel.css";

function getData(result) {
    return result?.data ?? result ?? {};
}

function getRequests(result) {
    const data = getData(result);

    return Array.isArray(data)
        ? data
        : Array.isArray(data.items)
            ? data.items
            : Array.isArray(data.requests)
                ? data.requests
                : [];
}

function formatStatus(status) {
    return String(status || "")
        .replaceAll("_", " ")
        .replace(/\b\w/g, letter => letter.toUpperCase());
}

function formatDate(value) {
    if (!value) return "—";

    const date = new Date(value);

    return Number.isNaN(date.getTime())
        ? "—"
        : date.toLocaleString("en-IN");
}

function numberValue(value) {
    const number = Number(value);
    return Number.isFinite(number) ? number : 0;
}

export default function StockRequestManagementPanel() {
    const [requests, setRequests] = useState([]);
    const [activeFilter, setActiveFilter] = useState("pending");
    const [reviewQuantities, setReviewQuantities] = useState({});
    const [issueQuantities, setIssueQuantities] = useState({});
    const [reviewNotes, setReviewNotes] = useState({});
    const [issueNotes, setIssueNotes] = useState({});

    const [loading, setLoading] = useState(true);
    const [savingId, setSavingId] = useState("");
    const [error, setError] = useState("");
    const [notice, setNotice] = useState("");

    const loadRequests = useCallback(async () => {
        setLoading(true);
        setError("");

        try {
            const params = {
                page: 1,
                per_page: 50,
            };

            if (activeFilter !== "all") {
                params.status = activeFilter;
            }

            const result = await fetchBusinessStockRequests(params);
            const list = getRequests(result);

            setRequests(list);

            // Prepare default review quantities and issuance quantities.
            setReviewQuantities(previous => {
                const next = { ...previous };

                list.forEach(request => {
                    if (request.status !== "pending") return;

                    (request.items || []).forEach(item => {
                        const key = `${request.id}:${item.id}`;

                        if (next[key] === undefined) {
                            next[key] = String(item.requested_quantity ?? "0");
                        }
                    });
                });

                return next;
            });

            setIssueQuantities(previous => {
                const next = { ...previous };

                list.forEach(request => {
                    if (request.status !== "approved") return;

                    (request.items || []).forEach(item => {
                        const key = `${request.id}:${item.id}`;
                        const remaining = Math.max(
                            0,
                            numberValue(item.approved_quantity) -
                            numberValue(item.issued_quantity)
                        );

                        if (next[key] === undefined) {
                            next[key] = remaining > 0 ? String(remaining) : "";
                        }
                    });
                });

                return next;
            });
        } catch (err) {
            setError(err.message || "Unable to load stock requests.");
        } finally {
            setLoading(false);
        }
    }, [activeFilter]);

    useEffect(() => {
        loadRequests();
    }, [loadRequests]);

    function updateReviewQuantity(requestId, itemId, value) {
        const key = `${requestId}:${itemId}`;

        setReviewQuantities(previous => ({
            ...previous,
            [key]: value,
        }));
    }

    function updateIssueQuantity(requestId, itemId, value) {
        const key = `${requestId}:${itemId}`;

        setIssueQuantities(previous => ({
            ...previous,
            [key]: value,
        }));
    }

    async function submitReview(request, rejectAll = false) {
        setError("");
        setNotice("");

        const items = (request.items || []).map(item => {
            const key = `${request.id}:${item.id}`;

            return {
                stock_request_item_id: item.id,
                approved_quantity: rejectAll
                    ? 0
                    : Number(reviewQuantities[key]),
            };
        });

        const invalidItem = items.find((item, index) => {
            const requested = numberValue(
                request.items[index].requested_quantity
            );

            return (
                !Number.isFinite(item.approved_quantity) ||
                item.approved_quantity < 0 ||
                item.approved_quantity > requested
            );
        });

        if (invalidItem) {
            setError(
                "Approved quantities must be zero or greater and cannot exceed requested quantities."
            );
            return;
        }

        const confirmed = window.confirm(
            rejectAll
                ? "Reject this entire stock request?"
                : "Submit your approval quantities for this request?"
        );

        if (!confirmed) return;

        setSavingId(request.id);

        try {
            await reviewStockRequest(request.id, {
                items,
                review_notes: reviewNotes[request.id] || "",
            });

            setNotice(
                rejectAll
                    ? "Stock request rejected."
                    : "Stock request reviewed successfully."
            );

            await loadRequests();
        } catch (err) {
            setError(err.message || "Unable to review stock request.");
        } finally {
            setSavingId("");
        }
    }

    async function submitIssuance(request) {
        setError("");
        setNotice("");

        const items = (request.items || [])
            .map(item => {
                const key = `${request.id}:${item.id}`;
                const quantity = Number(issueQuantities[key] || 0);

                return {
                    stock_request_item_id: item.id,
                    quantity,
                };
            })
            .filter(item => item.quantity > 0);

        if (items.length === 0) {
            setError("Enter at least one quantity to issue.");
            return;
        }

        for (const entry of items) {
            const requestItem = request.items.find(
                item => String(item.id) === String(entry.stock_request_item_id)
            );

            const remaining =
                numberValue(requestItem.approved_quantity) -
                numberValue(requestItem.issued_quantity);

            if (
                !Number.isFinite(entry.quantity) ||
                entry.quantity <= 0 ||
                entry.quantity > remaining
            ) {
                setError(
                    `Issuance quantity for ${requestItem.part_name} must be greater than zero and cannot exceed the remaining approved quantity (${remaining}).`
                );
                return;
            }
        }

        const confirmed = window.confirm(
            "Issue the selected quantities? This will deduct inventory stock and create job costing entries."
        );

        if (!confirmed) return;

        setSavingId(request.id);

        try {
            const result = await issueStockRequest(request.id, {
                items,
                notes: issueNotes[request.id] || "",
            });

            const data = getData(result);

            setNotice(
                `Stock issued successfully. Total issued cost: ₹${numberValue(
                    data.total_issued_cost
                ).toLocaleString("en-IN", {
                    minimumFractionDigits: 2,
                    maximumFractionDigits: 2,
                })}`
            );

            await loadRequests();
        } catch (err) {
            setError(err.message || "Unable to issue stock.");
        } finally {
            setSavingId("");
        }
    }

    function getRemaining(item) {
        return Math.max(
            0,
            numberValue(item.approved_quantity) -
            numberValue(item.issued_quantity)
        );
    }

    return (
        <section className="stock-request-management">
            <div className="srm-header">
                <div>
                    <span className="srm-eyebrow">INVENTORY OPERATIONS</span>
                    <h2>Technician Stock Requests</h2>
                    <p>
                        Review parts requests, approve quantities and issue
                        approved inventory to service jobs.
                    </p>
                </div>

                <button
                    type="button"
                    className="srm-refresh"
                    onClick={loadRequests}
                    disabled={loading || Boolean(savingId)}
                >
                    ↻ Refresh
                </button>
            </div>

            {error && (
                <div className="srm-message srm-error">
                    {error}
                    <button type="button" onClick={() => setError("")}>×</button>
                </div>
            )}

            {notice && (
                <div className="srm-message srm-success">
                    {notice}
                    <button type="button" onClick={() => setNotice("")}>×</button>
                </div>
            )}

            <div className="srm-filters">
                {[
                    ["pending", "Pending"],
                    ["approved", "Approved"],
                    ["rejected", "Rejected"],
                    ["all", "All Requests"],
                ].map(([value, label]) => (
                    <button
                        type="button"
                        key={value}
                        className={activeFilter === value ? "active" : ""}
                        onClick={() => setActiveFilter(value)}
                    >
                        {label}
                    </button>
                ))}
            </div>

            {loading ? (
                <div className="srm-empty">Loading stock requests...</div>
            ) : requests.length === 0 ? (
                <div className="srm-empty">
                    No {activeFilter === "all" ? "" : activeFilter} stock
                    requests found.
                </div>
            ) : (
                <div className="srm-list">
                    {requests.map(request => {
                        const isPending = request.status === "pending";
                        const isApproved = request.status === "approved";

                        const remainingItems = (request.items || []).filter(
                            item => getRemaining(item) > 0
                        );

                        const fullyIssued =
                            isApproved && remainingItems.length === 0;

                        return (
                            <article className="srm-card" key={request.id}>
                                <div className="srm-card-header">
                                    <div>
                                        <span className="srm-request-id">
                                            REQUEST #{String(request.id).slice(0, 8)}
                                        </span>
                                        <h3>
                                            Job {request.job_number || "—"}
                                        </h3>
                                        <p>
                                            Technician:{" "}
                                            <strong>
                                                {request.technician_name || "—"}
                                            </strong>
                                        </p>
                                    </div>

                                    <span className={`srm-status ${request.status}`}>
                                        {formatStatus(request.status)}
                                    </span>
                                </div>

                                <div className="srm-meta">
                                    <span>
                                        Submitted: {formatDate(request.created_at)}
                                    </span>
                                    {request.reviewed_at && (
                                        <span>
                                            Reviewed: {formatDate(request.reviewed_at)}
                                        </span>
                                    )}
                                </div>

                                {request.request_notes && (
                                    <div className="srm-notes">
                                        <strong>Technician notes</strong>
                                        <p>{request.request_notes}</p>
                                    </div>
                                )}

                                <div className="srm-items">
                                    <div className="srm-items-heading">
                                        <strong>Requested parts</strong>
                                        <span>
                                            {(request.items || []).length} item(s)
                                        </span>
                                    </div>

                                    {(request.items || []).map(item => {
                                        const key = `${request.id}:${item.id}`;
                                        const remaining = getRemaining(item);

                                        return (
                                            <div className="srm-item" key={item.id}>
                                                <div className="srm-item-info">
                                                    <strong>{item.part_name || "Inventory item"}</strong>
                                                    <small>
                                                        {item.sku ? `SKU: ${item.sku} · ` : ""}
                                                        Unit: {item.unit || "piece"}
                                                    </small>
                                                    {item.notes && (
                                                        <small>Technician note: {item.notes}</small>
                                                    )}
                                                </div>

                                                <div className="srm-quantities">
                                                    <div>
                                                        <small>Requested</small>
                                                        <strong>{item.requested_quantity}</strong>
                                                    </div>

                                                    <div>
                                                        <small>Approved</small>
                                                        <strong>{item.approved_quantity}</strong>
                                                    </div>

                                                    <div>
                                                        <small>Issued</small>
                                                        <strong>{item.issued_quantity}</strong>
                                                    </div>
                                                </div>

                                                {isPending && (
                                                    <label className="srm-quantity-input">
                                                        Approve quantity
                                                        <input
                                                            type="number"
                                                            min="0"
                                                            max={numberValue(item.requested_quantity)}
                                                            step="0.01"
                                                            value={reviewQuantities[key] ?? ""}
                                                            onChange={event =>
                                                                updateReviewQuantity(
                                                                    request.id,
                                                                    item.id,
                                                                    event.target.value
                                                                )
                                                            }
                                                        />
                                                    </label>
                                                )}

                                                {isApproved && remaining > 0 && (
                                                    <label className="srm-quantity-input">
                                                        Issue quantity
                                                        <input
                                                            type="number"
                                                            min="0"
                                                            max={remaining}
                                                            step="0.01"
                                                            value={issueQuantities[key] ?? ""}
                                                            onChange={event =>
                                                                updateIssueQuantity(
                                                                    request.id,
                                                                    item.id,
                                                                    event.target.value
                                                                )
                                                            }
                                                        />
                                                        <small>
                                                            Remaining approved: {remaining}
                                                        </small>
                                                    </label>
                                                )}

                                                {isApproved && remaining === 0 && (
                                                    <span className="srm-issued-label">
                                                        Fully issued
                                                    </span>
                                                )}
                                            </div>
                                        );
                                    })}
                                </div>

                                {isPending && (
                                    <div className="srm-action-area">
                                        <label>
                                            Review notes
                                            <textarea
                                                rows="2"
                                                maxLength="2000"
                                                value={reviewNotes[request.id] || ""}
                                                onChange={event =>
                                                    setReviewNotes(previous => ({
                                                        ...previous,
                                                        [request.id]: event.target.value,
                                                    }))
                                                }
                                                placeholder="Optional approval or rejection notes..."
                                            />
                                        </label>

                                        <div className="srm-actions">
                                            <button
                                                type="button"
                                                className="srm-reject"
                                                disabled={Boolean(savingId)}
                                                onClick={() => submitReview(request, true)}
                                            >
                                                Reject Request
                                            </button>

                                            <button
                                                type="button"
                                                className="srm-approve"
                                                disabled={Boolean(savingId)}
                                                onClick={() => submitReview(request)}
                                            >
                                                {savingId === request.id
                                                    ? "Saving..."
                                                    : "Submit Approval"}
                                            </button>
                                        </div>
                                    </div>
                                )}

                                {isApproved && !fullyIssued && (
                                    <div className="srm-action-area">
                                        <label>
                                            Issuance notes
                                            <textarea
                                                rows="2"
                                                maxLength="1000"
                                                value={issueNotes[request.id] || ""}
                                                onChange={event =>
                                                    setIssueNotes(previous => ({
                                                        ...previous,
                                                        [request.id]: event.target.value,
                                                    }))
                                                }
                                                placeholder="Optional stock issuance notes..."
                                            />
                                        </label>

                                        <button
                                            type="button"
                                            className="srm-issue"
                                            disabled={Boolean(savingId)}
                                            onClick={() => submitIssuance(request)}
                                        >
                                            {savingId === request.id
                                                ? "Issuing..."
                                                : "Issue Selected Stock"}
                                        </button>
                                    </div>
                                )}

                                {fullyIssued && (
                                    <div className="srm-fully-issued">
                                        All approved quantities have been issued.
                                    </div>
                                )}

                                {request.review_notes && (
                                    <div className="srm-notes">
                                        <strong>Manager review notes</strong>
                                        <p>{request.review_notes}</p>
                                    </div>
                                )}
                            </article>
                        );
                    })}
                </div>
            )}
        </section>
    );
}