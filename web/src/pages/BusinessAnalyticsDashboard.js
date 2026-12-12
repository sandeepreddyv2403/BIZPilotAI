import React, { useCallback, useEffect, useMemo, useState } from "react";
import { fetchBusinessAnalytics } from "../api/businessAnalyticsApi";
import "./BusinessAnalyticsDashboard.css";

const money = value => new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 }).format(Number(value || 0));
const iso = date => `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;

export default function BusinessAnalyticsDashboard({ backendStatus, role, businessName, onCustomers }) {
    const today = useMemo(() => new Date(), []);
    const [range, setRange] = useState("30");
    const [startDate, setStartDate] = useState(() => iso(new Date(today.getTime() - 29 * 86400000)));
    const [endDate, setEndDate] = useState(() => iso(today));
    const [data, setData] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

    const load = useCallback(async () => {
        setLoading(true);
        setError("");
        try {
            const result = await fetchBusinessAnalytics({ startDate, endDate });
            setData(result);
        } catch (err) {
            setError(err.message || "Unable to load business analytics.");
        } finally {
            setLoading(false);
        }
    }, [startDate, endDate]);

    useEffect(() => { load(); }, [load]);

    const chooseRange = days => {
        setRange(String(days));
        const end = new Date();
        const start = new Date();
        start.setDate(start.getDate() - (days - 1));
        setStartDate(iso(start));
        setEndDate(iso(end));
    };

    const summary = data?.summary || {};
    const inventory = data?.inventory || {};
    const trend = data?.job_trend || [];
    const maxJobs = Math.max(1, ...trend.map(item => Number(item.jobs || 0)));

    return (
        <div className="biz-analytics">
            <section className="ba-welcome">
                <div><span className="ba-eyebrow">BUSINESS INTELLIGENCE</span><h2>Your business at a glance</h2><p>Operational performance and inventory health, based on your recorded business data.</p></div>
                <div className="ba-welcome-mark">B</div>
            </section>

            <div className="ba-toolbar">
                <div><h3>Performance overview</h3><p>Choose a period to update the analytics.</p></div>
                <div className="ba-filters">
                    {[7, 30, 90].map(days => <button key={days} className={range === String(days) ? "active" : ""} onClick={() => chooseRange(days)}>{days} days</button>)}
                    <label>From <input type="date" value={startDate} max={endDate} onChange={e => { setRange("custom"); setStartDate(e.target.value); }} /></label>
                    <label>To <input type="date" value={endDate} min={startDate} onChange={e => { setRange("custom"); setEndDate(e.target.value); }} /></label>
                </div>
            </div>

            {error && <div className="ba-error"><span>{error}</span><button onClick={load}>Retry</button></div>}
            {loading && !data ? <div className="ba-loading">Loading your business analytics…</div> : (
                <>
                    <div className="ba-section-label">JOB & CUSTOMER PERFORMANCE</div>
                    <div className="ba-grid">
                        <Metric label="Total jobs" value={summary.total_jobs ?? 0} hint="Created in selected period" icon="▣" />
                        <Metric label="Active jobs" value={summary.active_jobs ?? 0} hint="Currently in progress" icon="◷" />
                        <Metric label="Completed jobs" value={summary.completed_jobs ?? 0} hint="Ready for delivery or delivered" icon="✓" />
                        <Metric label="New customers" value={summary.new_customers ?? 0} hint={`${summary.total_customers ?? 0} active customers overall`} icon="♙" />
                    </div>

                    <div className="ba-content-grid">
                        <section className="ba-panel ba-trend-panel">
                            <div className="ba-panel-heading"><div><h3>Job activity</h3><p>Daily jobs created and completed</p></div><span>{trend.length} days</span></div>
                            <div className="ba-chart">
                                {trend.filter((_, index) => trend.length <= 31 || index % Math.ceil(trend.length / 31) === 0).map(item => (
                                    <div className="ba-bar-group" key={item.date} title={`${item.date}: ${item.jobs} jobs, ${item.completed} completed`}>
                                        <div className="ba-bars"><i style={{ height: `${Math.max(3, Number(item.jobs) / maxJobs * 100)}%` }} /><b style={{ height: `${Math.max(2, Number(item.completed) / maxJobs * 100)}%` }} /></div>
                                        <small>{item.date.slice(8)}</small>
                                    </div>
                                ))}
                            </div>
                            <div className="ba-legend"><span><i /> Jobs created</span><span><i /> Completed</span></div>
                        </section>

                        <section className="ba-panel">
                            <div className="ba-panel-heading"><div><h3>Inventory health</h3><p>Current stock snapshot</p></div><span>LIVE</span></div>
                            <div className="ba-inventory-value">{money(inventory.estimated_inventory_value)}</div>
                            <small className="ba-muted">Estimated stock value · quantity × purchase price</small>
                            <div className="ba-stock-list">
                                <div><span>Active stock items</span><strong>{inventory.total_items ?? 0}</strong></div>
                                <div><span>Low stock</span><strong className="warn">{inventory.low_stock_count ?? 0}</strong></div>
                                <div><span>Out of stock</span><strong className="danger">{inventory.out_of_stock_count ?? 0}</strong></div>
                                <div><span>Pending stock requests</span><strong>{inventory.pending_requests ?? 0}</strong></div>
                            </div>
                        </section>
                    </div>

                    <div className="ba-section-label">RECORDED FINANCIAL ACTIVITY</div>
                    <div className="ba-grid ba-grid-three">
                        <Metric label="Completed job value" value={money(summary.completed_job_value)} hint="Final cost of completed jobs · not cash collected" icon="₹" />
                        <Metric label="Approved technician expenses" value={money(summary.approved_technician_expenses)} hint="Expenses approved during selected period" icon="↗" />
                        <Metric label="Pending expenses" value={money(summary.pending_expense_amount)} hint={`${summary.pending_expenses ?? 0} submissions awaiting review`} icon="◷" />
                    </div>
                    <div className="ba-disclaimer">{data?.financial_note || "Financial figures reflect recorded job costs and expense approvals. They are not a cash-flow or profit statement."}</div>
                </>
            )}

            <div className="ba-system-row"><span>Backend: <strong>{backendStatus}</strong></span><span>Role: <strong>{role || "Member"}</strong></span><span>Business: <strong>{businessName}</strong></span><button onClick={onCustomers}>Manage customers →</button></div>
        </div>
    );
}

function Metric({ label, value, hint, icon }) {
    return <article className="ba-metric"><div className="ba-metric-icon">{icon}</div><div className="ba-metric-value">{value}</div><div className="ba-metric-label">{label}</div><div className="ba-metric-hint">{hint}</div></article>;
}
