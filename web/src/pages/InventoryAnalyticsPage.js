import React, { useCallback, useEffect, useMemo, useState } from "react";
import { fetchInventoryAnalytics } from "../api/inventoryAnalyticsApi";
import "./InventoryAnalyticsPage.css";

const money = value => new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 }).format(Number(value || 0));
const iso = date => `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;

export default function InventoryAnalyticsPage() {
    const today = useMemo(() => new Date(), []);
    const [range, setRange] = useState("30");
    const [startDate, setStartDate] = useState(() => iso(new Date(today.getTime() - 29 * 86400000)));
    const [endDate, setEndDate] = useState(() => iso(today));
    const [data, setData] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

    const load = useCallback(async () => {
        setLoading(true); setError("");
        try { setData(await fetchInventoryAnalytics({ startDate, endDate })); }
        catch (err) { setError(err.message || "Unable to load inventory analytics."); }
        finally { setLoading(false); }
    }, [startDate, endDate]);
    useEffect(() => { load(); }, [load]);

    const choose = days => {
        const end = new Date(); const start = new Date();
        start.setDate(start.getDate() - (days - 1));
        setRange(String(days)); setStartDate(iso(start)); setEndDate(iso(end));
    };

    const summary = data?.summary || {};
    const fast = data?.fast_moving_items || [];
    const slow = data?.slow_moving_items || [];
    const trend = data?.purchase_trend || [];
    const maxPurchase = Math.max(1, ...trend.map(row => Number(row.purchase_value || 0)));

    return <div className="ia-page">
        <section className="ia-hero"><div><span>BUSINESS INTELLIGENCE · M8 PHASE 4</span><h2>Inventory analytics</h2><p>Understand stock consumption, product movement and recorded purchasing activity.</p></div><div className="ia-hero-icon">▤</div></section>
        <section className="ia-toolbar"><div><h3>Inventory performance</h3><p>Movement and purchase figures use recorded inventory transactions.</p></div><div className="ia-filters">{[7, 30, 90].map(n => <button key={n} className={range === String(n) ? "active" : ""} onClick={() => choose(n)}>{n} days</button>)}<label>From <input type="date" value={startDate} max={endDate} onChange={e => { setRange("custom"); setStartDate(e.target.value); }} /></label><label>To <input type="date" value={endDate} min={startDate} onChange={e => { setRange("custom"); setEndDate(e.target.value); }} /></label><button onClick={load}>Refresh</button></div></section>
        {error && <div className="ia-error">{error} <button onClick={load}>Retry</button></div>}
        {loading && !data ? <div className="ia-loading">Loading inventory analytics…</div> : data && <>
            <div className="ia-metrics">
                <Metric label="Current inventory value" value={money(summary.current_inventory_value)} hint="Current quantity × purchase price" />
                <Metric label="Purchase value" value={money(summary.purchase_value)} hint="Recorded stock-in transactions" />
                <Metric label="Stock consumed" value={`${Number(summary.quantity_issued || 0).toLocaleString("en-IN")} units`} hint="Recorded stock-out quantity" />
                <Metric label="Items in catalogue" value={summary.active_items || 0} hint={`${summary.low_stock_items || 0} low · ${summary.out_of_stock_items || 0} out of stock`} />
            </div>
            <div className="ia-grid">
                <section className="ia-panel"><h3>Fast-moving products</h3><p>Highest recorded stock usage in this period</p><MovementTable rows={fast} empty="No stock-out transactions in this period." /></section>
                <section className="ia-panel"><h3>Slow-moving products</h3><p>Current stocked items with the lowest recorded movement</p><MovementTable rows={slow} empty="No stocked items found." /></section>
            </div>
            <section className="ia-panel ia-trend"><h3>Purchase activity</h3><p>Recorded stock-in purchase value by transaction date</p>{trend.length ? <div className="ia-bars">{trend.map(row => <div className="ia-bar-col" key={row.date} title={`${row.date}: ${money(row.purchase_value)}`}><strong>{money(row.purchase_value)}</strong><div className="ia-bar-track"><i style={{ height: `${Math.max(4, Number(row.purchase_value || 0) / maxPurchase * 100)}%` }} /></div><small>{new Date(`${row.date}T00:00:00`).toLocaleDateString("en-IN", { day: "2-digit", month: "short" })}</small></div>)}</div> : <div className="ia-empty">No stock-in purchase transactions in this period.</div>}</section>
            <div className="ia-note">{(data.notes || []).map(note => <p key={note}>{note}</p>)}</div>
        </>}
    </div>;
}

function Metric({ label, value, hint }) { return <article className="ia-metric"><span>{label}</span><strong>{value}</strong><small>{hint}</small></article>; }
function MovementTable({ rows, empty }) { return rows.length ? <div className="ia-table-wrap"><table className="ia-table"><thead><tr><th>Product</th><th>SKU</th><th>Used</th><th>On hand</th></tr></thead><tbody>{rows.map(row => <tr key={row.item_id}><td><strong>{row.part_name}</strong></td><td>{row.sku || "—"}</td><td>{Number(row.quantity_used || 0).toLocaleString("en-IN")} {row.unit}</td><td>{Number(row.quantity_on_hand || 0).toLocaleString("en-IN")} {row.unit}</td></tr>)}</tbody></table></div> : <div className="ia-empty">{empty}</div>; }
