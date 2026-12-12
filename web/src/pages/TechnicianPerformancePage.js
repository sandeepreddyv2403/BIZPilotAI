import React, { useCallback, useEffect, useMemo, useState } from "react";
import { fetchTechnicianPerformance } from "../api/technicianPerformanceApi";
import "./TechnicianPerformancePage.css";

const iso = (date) => `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
const money = (value) => new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 }).format(Number(value || 0));

export default function TechnicianPerformancePage() {
    const [range, setRange] = useState("30");
    const [endDate, setEndDate] = useState(() => iso(new Date()));
    const [startDate, setStartDate] = useState(() => { const d = new Date(); d.setDate(d.getDate() - 29); return iso(d); });
    const [data, setData] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

    const load = useCallback(async () => {
        setLoading(true); setError("");
        try { setData(await fetchTechnicianPerformance({ startDate, endDate })); }
        catch (e) { setError(e.message || "Unable to load technician performance."); }
        finally { setLoading(false); }
    }, [startDate, endDate]);
    useEffect(() => { load(); }, [load]);

    const choose = (days) => {
        const end = new Date(); const start = new Date(); start.setDate(start.getDate() - (days - 1));
        setRange(String(days)); setStartDate(iso(start)); setEndDate(iso(end));
    };
    const summary = data?.summary || {};
    const technicians = data?.technicians || [];

    return <div className="tp-page">
        <section className="tp-hero"><div><span>BUSINESS INTELLIGENCE · M8 PHASE 3</span><h2>Technician performance</h2><p>Understand workload, completed jobs, turnaround time and approved expenses.</p></div><div className="tp-hero-icon">♙</div></section>
        <section className="tp-toolbar"><div><h3>Performance overview</h3><p>Based on jobs assigned to active technicians in the selected period.</p></div><div className="tp-filters">{[7, 30, 90].map(n => <button key={n} className={range === String(n) ? "active" : ""} onClick={() => choose(n)}>{n} days</button>)}<label>From <input type="date" value={startDate} max={endDate} onChange={e => { setRange("custom"); setStartDate(e.target.value); }} /></label><label>To <input type="date" value={endDate} min={startDate} onChange={e => { setRange("custom"); setEndDate(e.target.value); }} /></label><button onClick={load}>Refresh</button></div></section>
        {error && <div className="tp-error">{error} <button onClick={load}>Retry</button></div>}
        {loading && !data ? <div className="tp-empty">Loading technician performance…</div> : <>
            <div className="tp-metrics">
                <Metric label="Active technicians" value={summary.technicians || 0} hint="Currently active business members" />
                <Metric label="Assigned jobs" value={summary.assigned_jobs || 0} hint="Jobs created in selected period" />
                <Metric label="Completed jobs" value={summary.completed_jobs || 0} hint={`${Number(summary.completion_rate_percent || 0).toFixed(1)}% completion rate`} />
                <Metric label="Active workload" value={summary.active_jobs || 0} hint={`${summary.pending_jobs || 0} awaiting work`} />
            </div>
            <div className="tp-expense-summary"><div><span>Approved technician expenses</span><strong>{money(summary.approved_expenses)}</strong></div><div><span>Pending expense submissions</span><strong>{money(summary.pending_expenses)}</strong></div></div>
            <section className="tp-panel"><div className="tp-heading"><div><h3>Technician leaderboard</h3><p>{technicians.length} active technicians · sorted by completed jobs</p></div></div>
                <div className="tp-table-wrap"><table className="tp-table"><thead><tr><th>Technician</th><th>Assigned</th><th>Completed</th><th>Active</th><th>Pending</th><th>Completion rate</th><th>Avg. completion time</th><th>Approved expenses</th></tr></thead><tbody>
                    {technicians.map((t, index) => <tr key={t.technician_id}><td><div className="tp-person"><span className="tp-rank">{index + 1}</span><strong>{t.technician_name}</strong></div></td><td>{t.total_jobs}</td><td className="tp-good">{t.completed_jobs}</td><td>{t.active_jobs}</td><td>{t.pending_jobs}</td><td><div className="tp-rate"><span>{Number(t.completion_rate_percent || 0).toFixed(1)}%</span><i><b style={{ width: `${Math.min(100, Math.max(0, Number(t.completion_rate_percent || 0)))}%` }} /></i></div></td><td>{t.average_completion_hours == null ? "—" : `${t.average_completion_hours} hrs`}</td><td>{money(t.approved_expenses)}</td></tr>)}
                </tbody></table>{!technicians.length && <div className="tp-empty">No active technicians found for this business.</div>}</div>
            </section>
            <p className="tp-note">{data?.notes?.job_period} {data?.notes?.completion_time} {data?.notes?.expenses}</p>
        </>}
    </div>;
}

function Metric({ label, value, hint }) { return <article className="tp-metric"><span>{label}</span><strong>{value}</strong><small>{hint}</small></article>; }
