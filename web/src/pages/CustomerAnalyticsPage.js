import React, { useCallback, useEffect, useMemo, useState } from "react";
import { fetchCustomerAnalytics } from "../api/customerAnalyticsApi";
import "./CustomerAnalyticsPage.css";

const iso = date => `${date.getFullYear()}-${String(date.getMonth()+1).padStart(2,"0")}-${String(date.getDate()).padStart(2,"0")}`;

export default function CustomerAnalyticsPage() {
    const today = useMemo(() => new Date(), []);
    const [range, setRange] = useState("30");
    const [startDate, setStartDate] = useState(() => iso(new Date(today.getTime()-29*86400000)));
    const [endDate, setEndDate] = useState(() => iso(today));
    const [data, setData] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");
    const load = useCallback(async () => {
        setLoading(true); setError("");
        try { setData(await fetchCustomerAnalytics({ startDate, endDate })); }
        catch (e) { setError(e.message || "Unable to load customer analytics."); }
        finally { setLoading(false); }
    }, [startDate, endDate]);
    useEffect(() => { load(); }, [load]);
    const choose = days => {
        const end = new Date(); const start = new Date();
        start.setDate(start.getDate() - (days - 1));
        setRange(String(days)); setStartDate(iso(start)); setEndDate(iso(end));
    };
    const s = data?.summary || {};
    const customers = data?.top_repeat_customers || [];
    return <div className="ca-page">
        <section className="ca-hero">
            <div><span>CUSTOMER INTELLIGENCE · M8 PHASE 5</span><h2>Customer analytics</h2>
            <p>Understand customer growth, repeat service activity and retention signals.</p></div>
            <div className="ca-mark">♙</div>
        </section>
        <section className="ca-toolbar">
            <div><h3>Customer overview</h3><p>Customer counts are business-wide; period metrics use the selected dates.</p></div>
            <div className="ca-filters">
                {[7,30,90].map(n => <button key={n} className={range===String(n)?"active":""} onClick={()=>choose(n)}>{n} days</button>)}
                <label>From <input type="date" value={startDate} max={endDate} onChange={e=>{setRange("custom");setStartDate(e.target.value);}} /></label>
                <label>To <input type="date" value={endDate} min={startDate} onChange={e=>{setRange("custom");setEndDate(e.target.value);}} /></label>
                <button onClick={load}>Refresh</button>
            </div>
        </section>
        {error && <div className="ca-error">{error} <button onClick={load}>Retry</button></div>}
        {loading && !data ? <div className="ca-empty">Loading customer analytics…</div> : <>
            <div className="ca-grid">
                <Metric label="Total customers" value={s.total_customers}/>
                <Metric label="Active customers" value={s.active_customers}/>
                <Metric label="New customers" value={s.new_customers} hint="Created in selected period"/>
                <Metric label="Customers with jobs" value={s.customers_with_jobs}/>
                <Metric label="Repeat customers" value={s.repeat_customers_lifetime} hint="More than one lifetime job"/>
                <Metric label="Repeat rate" value={`${Number(s.repeat_rate_percent||0).toFixed(1)}%`} hint="Among customers served in period"/>
                <Metric label="Recently served" value={s.customers_in_period}/>
                <Metric label="No service in 90+ days" value={s.inactive_90_days}/>
            </div>
            <section className="ca-panel">
                <div className="ca-panel-head"><div><h3>Top returning customers</h3><p>Ranked by lifetime service-job count</p></div></div>
                <div className="ca-table-wrap"><table className="ca-table"><thead><tr><th>Customer</th><th>Lifetime jobs</th><th>Last service job created</th></tr></thead>
                <tbody>{customers.map((c,i)=><tr key={`${c.customer_name}-${i}`}><td><strong>{c.customer_name}</strong></td><td>{c.total_jobs}</td><td>{c.last_service_at ? new Date(c.last_service_at).toLocaleDateString("en-IN") : "—"}</td></tr>)}</tbody></table>
                {!customers.length && <div className="ca-empty">No repeat customers found yet.</div>}</div>
            </section>
            <div className="ca-note">Repeat rate is based on lifetime job history for customers with at least one job created during the selected period. Customer contact details and private notes are not included.</div>
        </>}
    </div>;
}
function Metric({label,value,hint}) { return <article className="ca-metric"><span>{label}</span><strong>{value ?? 0}</strong><small>{hint || "Business customer data"}</small></article>; }
