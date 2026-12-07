import React, { useCallback, useEffect, useState } from "react";
import {
    fetchTechnicianRequestableItems,
    fetchMyStockRequests,
    createStockRequest,
} from "../api/inventoryApi";
import "./TechnicianStockRequestPanel.css";

function getData(result) {
    return result?.data ?? result ?? {};
}

function getList(result, keys = []) {
    const data = getData(result);

    if (Array.isArray(data)) return data;

    for (const key of keys) {
        if (Array.isArray(data?.[key])) return data[key];
    }

    return [];
}

function formatStatus(status) {
    return String(status || "pending")
        .replaceAll("_", " ")
        .replace(/\b\w/g, letter => letter.toUpperCase());
}

function formatDate(value) {
    if (!value) return "—";

    const date = new Date(value);

    if (Number.isNaN(date.getTime())) return "—";

    return date.toLocaleString("en-IN", {
        day: "2-digit",
        month: "short",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
    });
}

export default function TechnicianStockRequestPanel({ jobId }) {
    const [inventoryItems, setInventoryItems] = useState([]);
    const [requests, setRequests] = useState([]);

    const [selectedItemId, setSelectedItemId] = useState("");
    const [requestedQuantity, setRequestedQuantity] = useState("1");
    const [itemNotes, setItemNotes] = useState("");
    const [requestNotes, setRequestNotes] = useState("");
    const [requestItems, setRequestItems] = useState([]);

    const [loading, setLoading] = useState(true);
    const [submitting, setSubmitting] = useState(false);
    const [error, setError] = useState("");
    const [success, setSuccess] = useState("");

    const loadPanelData = useCallback(async () => {
        setLoading(true);
        setError("");

        try {
            const [itemsResult, requestsResult] = await Promise.all([
                fetchTechnicianRequestableItems(),
                fetchMyStockRequests(),
            ]);

            const items = getList(itemsResult, ["items", "inventory_items"]);
            const myRequests = getList(requestsResult, [
                "items",
                "requests",
                "stock_requests",
            ]);

            setInventoryItems(items);
            setRequests(myRequests);
        } catch (err) {
            setError(err.message || "Unable to load stock request information.");
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        loadPanelData();
    }, [loadPanelData]);

    function addRequestItem() {
        setError("");
        setSuccess("");

        if (!selectedItemId) {
            setError("Please select an inventory item.");
            return;
        }

        const quantity = Number(requestedQuantity);

        if (!Number.isFinite(quantity) || quantity <= 0) {
            setError("Enter a valid quantity greater than zero.");
            return;
        }

        if (requestItems.some(item => item.inventory_item_id === selectedItemId)) {
            setError("This part is already added to the request.");
            return;
        }

        const inventoryItem = inventoryItems.find(
            item => String(item.id) === String(selectedItemId)
        );

        if (!inventoryItem) {
            setError("Selected inventory item could not be found.");
            return;
        }

        setRequestItems(current => [
            ...current,
            {
                inventory_item_id: inventoryItem.id,
                part_name: inventoryItem.part_name || inventoryItem.name || "Inventory item",
                sku: inventoryItem.sku || "",
                unit: inventoryItem.unit || "unit",
                available_quantity: inventoryItem.quantity_on_hand,
                requested_quantity: quantity,
                notes: itemNotes.trim(),
            },
        ]);

        setSelectedItemId("");
        setRequestedQuantity("1");
        setItemNotes("");
    }

    function updateItemQuantity(itemId, value) {
        setRequestItems(current =>
            current.map(item =>
                item.inventory_item_id === itemId
                    ? { ...item, requested_quantity: value }
                    : item
            )
        );
    }

    function updateItemNotes(itemId, value) {
        setRequestItems(current =>
            current.map(item =>
                item.inventory_item_id === itemId
                    ? { ...item, notes: value }
                    : item
            )
        );
    }

    function removeRequestItem(itemId) {
        setRequestItems(current =>
            current.filter(item => item.inventory_item_id !== itemId)
        );
    }

    async function submitRequest(event) {
        event.preventDefault();

        setError("");
        setSuccess("");

        if (!jobId) {
            setError("The service job ID is missing.");
            return;
        }

        if (requestItems.length === 0) {
            setError("Add at least one part before submitting.");
            return;
        }

        const invalidItem = requestItems.find(item => {
            const quantity = Number(item.requested_quantity);
            return !Number.isFinite(quantity) || quantity <= 0;
        });

        if (invalidItem) {
            setError(`Enter a valid quantity for ${invalidItem.part_name}.`);
            return;
        }

        const payload = {
            service_job_id: jobId,
            request_notes: requestNotes.trim(),
            items: requestItems.map(item => ({
                inventory_item_id: item.inventory_item_id,
                requested_quantity: Number(item.requested_quantity),
                notes: item.notes || "",
            })),
        };

        setSubmitting(true);

        try {
            await createStockRequest(payload);

            setSuccess("Stock request submitted successfully.");
            setRequestItems([]);
            setRequestNotes("");
            await loadPanelData();
        } catch (err) {
            setError(err.message || "Unable to submit stock request.");
        } finally {
            setSubmitting(false);
        }
    }

    return (
        <section className="technician-stock-panel">
            <div className="tsp-heading">
                <div>
                    <span className="tsp-eyebrow">INVENTORY</span>
                    <h3>Request Parts</h3>
                    <p>Request the parts required to complete this repair job.</p>
                </div>

                <button
                    type="button"
                    className="tsp-refresh"
                    onClick={loadPanelData}
                    disabled={loading || submitting}
                >
                    ↻ Refresh
                </button>
            </div>

            {error && (
                <div className="tsp-message tsp-error">
                    {error}
                    <button type="button" onClick={() => setError("")}>×</button>
                </div>
            )}

            {success && (
                <div className="tsp-message tsp-success">
                    {success}
                    <button type="button" onClick={() => setSuccess("")}>×</button>
                </div>
            )}

            <form className="tsp-form" onSubmit={submitRequest}>
                <div className="tsp-section-title">
                    <strong>Add required parts</strong>
                    <span>{requestItems.length} selected</span>
                </div>

                {loading ? (
                    <p className="tsp-muted">Loading inventory...</p>
                ) : inventoryItems.length === 0 ? (
                    <div className="tsp-empty">
                        No active inventory items are currently available.
                    </div>
                ) : (
                    <>
                        <div className="tsp-add-grid">
                            <label>
                                Inventory part
                                <select
                                    value={selectedItemId}
                                    onChange={event => setSelectedItemId(event.target.value)}
                                >
                                    <option value="">Select a part</option>

                                    {inventoryItems
                                        .filter(item =>
                                            !requestItems.some(
                                                selected =>
                                                    String(selected.inventory_item_id) ===
                                                    String(item.id)
                                            )
                                        )
                                        .map(item => (
                                            <option key={item.id} value={item.id}>
                                                {item.part_name || item.name}
                                                {item.sku ? ` (${item.sku})` : ""}
                                            </option>
                                        ))}
                                </select>
                            </label>

                            <label>
                                Quantity
                                <input
                                    type="number"
                                    min="0.01"
                                    step="0.01"
                                    value={requestedQuantity}
                                    onChange={event =>
                                        setRequestedQuantity(event.target.value)
                                    }
                                />
                            </label>
                        </div>

                        <label className="tsp-full-field">
                            Part notes (optional)
                            <input
                                type="text"
                                maxLength="500"
                                value={itemNotes}
                                onChange={event => setItemNotes(event.target.value)}
                                placeholder="Why is this part required?"
                            />
                        </label>

                        <button
                            type="button"
                            className="tsp-add-button"
                            onClick={addRequestItem}
                        >
                            + Add part
                        </button>
                    </>
                )}

                {requestItems.length > 0 && (
                    <div className="tsp-selected-items">
                        <strong>Selected parts</strong>

                        {requestItems.map(item => (
                            <div className="tsp-selected-item" key={item.inventory_item_id}>
                                <div className="tsp-item-info">
                                    <strong>{item.part_name}</strong>
                                    <small>
                                        {item.sku ? `SKU: ${item.sku} · ` : ""}
                                        Available: {item.available_quantity ?? "—"} {item.unit}
                                    </small>
                                </div>

                                <label>
                                    Quantity
                                    <input
                                        type="number"
                                        min="0.01"
                                        step="0.01"
                                        value={item.requested_quantity}
                                        onChange={event =>
                                            updateItemQuantity(
                                                item.inventory_item_id,
                                                event.target.value
                                            )
                                        }
                                    />
                                </label>

                                <button
                                    type="button"
                                    className="tsp-remove-button"
                                    onClick={() => removeRequestItem(item.inventory_item_id)}
                                    aria-label={`Remove ${item.part_name}`}
                                >
                                    Remove
                                </button>

                                <label className="tsp-item-notes">
                                    Item notes
                                    <input
                                        type="text"
                                        maxLength="500"
                                        value={item.notes}
                                        onChange={event =>
                                            updateItemNotes(
                                                item.inventory_item_id,
                                                event.target.value
                                            )
                                        }
                                        placeholder="Optional note"
                                    />
                                </label>
                            </div>
                        ))}
                    </div>
                )}

                <label className="tsp-full-field">
                    Request notes
                    <textarea
                        rows="3"
                        maxLength="2000"
                        value={requestNotes}
                        onChange={event => setRequestNotes(event.target.value)}
                        placeholder="Describe why these parts are needed for this job..."
                    />
                </label>

                <button
                    type="submit"
                    className="tsp-submit-button"
                    disabled={submitting || loading || requestItems.length === 0}
                >
                    {submitting ? "Submitting..." : "Submit stock request"}
                </button>
            </form>

            <div className="tsp-history">
                <div className="tsp-section-title">
                    <strong>My stock requests</strong>
                    <span>{requests.length} request(s)</span>
                </div>

                {loading ? (
                    <p className="tsp-muted">Loading request history...</p>
                ) : requests.length === 0 ? (
                    <div className="tsp-empty">
                        You haven't submitted any stock requests yet.
                    </div>
                ) : (
                    requests.map(request => (
                        <article className="tsp-request-card" key={request.id}>
                            <div className="tsp-request-top">
                                <strong>
                                    Request #{String(request.id).slice(0, 8)}
                                </strong>
                                <span className={`tsp-status ${request.status || "pending"}`}>
                                    {formatStatus(request.status)}
                                </span>
                            </div>

                            <small>
                                Submitted: {formatDate(request.created_at)}
                            </small>

                            {request.request_notes && (
                                <p>{request.request_notes}</p>
                            )}

                            <div className="tsp-request-lines">
                                {(request.items || []).map(item => (
                                    <div key={item.id}>
                                        <span>{item.part_name}</span>
                                        <small>
                                            Requested: {item.requested_quantity}
                                            {" · "}
                                            Approved: {item.approved_quantity ?? "—"}
                                            {" · "}
                                            Issued: {item.issued_quantity ?? "—"}
                                        </small>
                                    </div>
                                ))}
                            </div>

                            {request.review_notes && (
                                <div className="tsp-review-notes">
                                    <strong>Review notes</strong>
                                    <p>{request.review_notes}</p>
                                </div>
                            )}
                        </article>
                    ))
                )}
            </div>
        </section>
    );
}