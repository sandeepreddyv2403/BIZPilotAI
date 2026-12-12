import React, { useCallback, useEffect, useMemo, useState } from "react";
import { fetchJobProfitability } from "../api/jobProfitabilityApi";
import "./JobProfitabilityPage.css";

const money = value => new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 }).format(Number(value || 0));
const iso = date => `${date.getFullYear()}-${String(date.getMonth()+1).padStart(2,"0")}-${String(date.getDate()).padStart(2,"0")}`;

export default function JobProfitabilityPage() {
    const today = useMemo(() => new Date(), []);
    const [range, setRange] = useState("30");
    const [startDate, setStartDate] = useState(() => iso(new Date(today.getTime()-29*86400000)));
    const [endDate, setEndDate] = useState(() => iso(today));
    const [data, setData] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");
    const load = useCallback(async () => { setLoading(true); setError(""); try { setData(await fetchJobProfitability({startDate,endDate})); } catch(e) { setError(e.message || "Unable to load profitability."); } finally { setLoading(false); } }, [startDate,endDate]);
    useEffect(() => { load(); }, [load]);
    const choose = days => { const end=new Date(); const start=new Date(); start.setDate(start.getDate()-(days-1)); setRange(String(days)); setStartDate(iso(start)); setEndDate(iso(end)); };
    const summary=data?.summary || {}; const breakdown=data?.cost_breakdown || {}; const jobs=data?.jobs || [];
    return <div className="jp-page">
        <section className="jp-hero"><div><span>BUSINESS INTELLIGENCE · M8 PHASE 2</span><h2>Job profitability</h2><p>Understand the recorded cost and gross profit of every completed repair.</p></div><div className="jp-hero-mark">₹</div></section>
        <section className="jp-toolbar"><div><h3>Profitability overview</h3><p>Only completed jobs contribute to actual gross profit.</p></div><div className="jp-filters">{[7,30,90].map(n=><button key={n} className={range===String(n)?"active":""} onClick={()=>choose(n)}>{n} days</button>)}<label>From <input type="date" value={startDate} max={endDate} onChange={e=>{setRange("custom");setStartDate(e.target.value);}} /></label><label>To <input type="date" value={endDate} min={startDate} onChange={e=>{setRange("custom");setEndDate(e.target.value);}} /></label><button onClick={load}>Refresh</button></div></section>
        {error && <div className="jp-error">{error} <button onClick={load}>Retry</button></div>}
        {loading && !data ? <div className="jp-loading">Calculating job profitability…</div> : <>
            <div className="jp-metrics">
                <Metric label="Completed job value" value={money(summary.completed_job_revenue)} hint={`${summary.completed_jobs||0} completed jobs`} />
                <Metric label="Recorded job costs" value={money(summary.recorded_job_cost)} hint="Parts + labour + other" />
                <Metric label="Gross job profit" value={money(summary.gross_profit)} hint="Before business overheads" positive={Number(summary.gross_profit)>=0} />
                <Metric label="Gross margin" value={`${Number(summary.gross_margin_percent||0).toFixed(1)}%`} hint={`Average ${money(summary.average_profit_per_job)} per completed job`} />
            </div>
            <div className="jp-grid"><section className="jp-panel"><h3>Cost breakdown</h3><p>Recorded costs across completed jobs</p><Cost label="Parts" value={breakdown.parts} total={summary.recorded_job_cost}/><Cost label="Labour" value={breakdown.labour} total={summary.recorded_job_cost}/><Cost label="Other" value={breakdown.other} total={summary.recorded_job_cost}/></section><section className="jp-panel"><h3>Job performance</h3><p>Completed jobs by profitability</p><div className="jp-status"><span>Profitable</span><strong>{summary.profitable_jobs||0}</strong></div><div className="jp-status loss"><span>Loss-making</span><strong>{summary.loss_making_jobs||0}</strong></div><div className="jp-status"><span>Break-even</span><strong>{summary.break_even_jobs||0}</strong></div></section></div>
            <section className="jp-panel jp-table-panel"><div className="jp-table-heading"><div><h3>Job-level profitability</h3><p>{jobs.length} jobs created in selected period</p></div></div><div className="jp-table-wrap"><table className="jp-table"><thead><tr><th>Job</th><th>Customer</th><th>Status</th><th>Parts</th><th>Labour</th><th>Other</th><th>Total cost</th><th>Job value</th><th>Gross profit</th></tr></thead><tbody>{jobs.map(job=><tr key={job.id}><td><strong>{job.job_number}</strong><small>{job.device_type} · {job.job_category}</small></td><td>{job.customer_name}</td><td><span className="jp-pill">{job.status.replaceAll("_"," ")}</span></td><td>{money(job.parts_cost)}</td><td>{money(job.labour_cost)}</td><td>{money(job.other_cost)}</td><td>{money(job.total_cost)}</td><td>{job.revenue===null?"—":money(job.revenue)}</td><td className={job.gross_profit===null?"":Number(job.gross_profit)<0?"jp-negative":"jp-positive"}>{job.gross_profit===null?"Pending completion":money(job.gross_profit)}{job.margin_percent!==null&&<small>{job.margin_percent}% margin</small>}</td></tr>)}</tbody></table>{!jobs.length&&<div className="jp-empty">No jobs found for this period.</div>}</div></section>
            <div className="jp-note">{data?.financial_note}</div>
        </>}
    </div>;
}
function Metric({label,value,hint,positive}) { return <article className="jp-metric"><span>{label}</span><strong className={positive===false?"jp-negative":""}>{value}</strong><small>{hint}</small></article>; }
function Cost({label,value,total}) { const amount=Number(value||0), denominator=Number(total||0), pct=denominator>0?amount/denominator*100:0; return <div className="jp-cost"><div><span>{label}</span><strong>{money(value)}</strong></div><div className="jp-track"><i style={{width:`${pct}%`}}/></div></div>; }
