import React, { useCallback, useEffect, useState } from "react";
import "./JobChecklistPanel.css";

const API_URL = "http://127.0.0.1:5001/api/v1";
function headers() {
  return { "Content-Type": "application/json", Authorization: `Bearer ${sessionStorage.getItem("bizpilot_access_token") || ""}` };
}
async function request(path, options = {}) {
  const response = await fetch(`${API_URL}${path}`, { ...options, headers: { ...headers(), ...(options.headers || {}) } });
  const body = await response.json().catch(() => ({}));
  if (!response.ok || body.success === false) throw new Error(body.message || body.error || `Request failed (${response.status})`);
  return body.data;
}

export default function JobChecklistPanel({ jobId, role = "owner" }) {
  const canManage = ["owner", "manager"].includes(String(role).toLowerCase());
  const [checklist, setChecklist] = useState({ items: [], summary: {} });
  const [templates, setTemplates] = useState([]);
  const [templateId, setTemplateId] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [showCreate, setShowCreate] = useState(false);
  const [name, setName] = useState("");
  const [category, setCategory] = useState("");
  const [description, setDescription] = useState("");
  const [itemLines, setItemLines] = useState("Check device condition\nVerify reported issue\nComplete repair\nPerform quality check");

  const load = useCallback(async () => {
    if (!jobId) return;
    setLoading(true); setError("");
    try {
      const [jobData, templateData] = await Promise.all([
        request(`/job-checklists/jobs/${encodeURIComponent(jobId)}`),
        canManage ? request("/job-checklists/templates") : Promise.resolve([]),
      ]);
      setChecklist(jobData || { items: [], summary: {} });
      setTemplates(Array.isArray(templateData) ? templateData : []);
    } catch (e) { setError(e.message || "Unable to load checklist"); }
    finally { setLoading(false); }
  }, [jobId, canManage]);
  useEffect(() => { load(); }, [load]);

  async function attach() {
    if (!templateId) return;
    setBusy(true); setError(""); setMessage("");
    try {
      const data = await request(`/job-checklists/jobs/${encodeURIComponent(jobId)}/attach`, { method: "POST", body: JSON.stringify({ template_id: templateId }) });
      setChecklist(data); setMessage("Checklist attached to this job.");
    } catch (e) { setError(e.message); }
    finally { setBusy(false); }
  }
  async function toggle(item) {
    setBusy(true); setError("");
    try {
      const data = await request(`/job-checklists/jobs/${encodeURIComponent(jobId)}/items/${encodeURIComponent(item.id)}`, { method: "PATCH", body: JSON.stringify({ is_completed: !item.is_completed, completion_notes: item.completion_notes || "" }) });
      setChecklist(data);
    } catch (e) { setError(e.message); }
    finally { setBusy(false); }
  }
  async function saveTemplate(event) {
    event.preventDefault();
    const items = itemLines.split("\n").map(s => s.trim()).filter(Boolean).map(title => ({ title, is_required: true }));
    if (!name.trim() || !items.length) { setError("Enter a template name and at least one checklist item."); return; }
    setBusy(true); setError("");
    try {
      await request("/job-checklists/templates", { method: "POST", body: JSON.stringify({ name: name.trim(), job_category: category.trim() || null, description: description.trim() || null, items }) });
      setName(""); setCategory(""); setDescription(""); setShowCreate(false);
      const list = await request("/job-checklists/templates"); setTemplates(Array.isArray(list) ? list : []);
      setMessage("Checklist template created. Select it to attach to a job.");
    } catch (e) { setError(e.message); }
    finally { setBusy(false); }
  }

  const summary = checklist.summary || {};
  return <section className="jcp-card">
    <div className="jcp-heading"><div><span className="jcp-eyebrow">REPAIR WORKFLOW</span><h3>Job checklist</h3><p>Track the required steps for this repair.</p></div><button type="button" className="jcp-refresh" onClick={load} disabled={loading}>↻</button></div>
    {error && <div className="jcp-alert error">{error}</div>}{message && <div className="jcp-alert success">{message}</div>}
    {loading ? <p className="jcp-muted">Loading checklist…</p> : checklist.items?.length ? <>
      <div className="jcp-progress"><div><strong>{summary.completed || 0} / {summary.total || 0} completed</strong><span>{summary.completion_percent || 0}%</span></div><div className="jcp-track"><i style={{ width: `${summary.completion_percent || 0}%` }} /></div><small>{summary.required_pending || 0} required steps remaining</small></div>
      <div className="jcp-items">{checklist.items.map(item => <label className={`jcp-item ${item.is_completed ? "done" : ""}`} key={item.id}><input type="checkbox" checked={!!item.is_completed} disabled={busy} onChange={() => toggle(item)} /><span className="jcp-item-copy"><strong>{item.title}</strong>{item.instructions && <small>{item.instructions}</small>}{item.completion_notes && <small>Note: {item.completion_notes}</small>}</span><em>{item.is_required ? "Required" : "Optional"}</em></label>)}</div>
      {summary.required_complete && <div className="jcp-complete">All required checklist steps are complete.</div>}
    </> : <div className="jcp-empty"><strong>No checklist attached</strong><p>Attach a reusable checklist template to guide this repair.</p></div>}
    {canManage && <div className="jcp-manager"><div className="jcp-attach"><select value={templateId} onChange={e => setTemplateId(e.target.value)}><option value="">Choose checklist template</option>{templates.map(t => <option key={t.id} value={t.id}>{t.name}{t.job_category ? ` · ${t.job_category}` : ""}</option>)}</select><button type="button" onClick={attach} disabled={!templateId || busy || !!checklist.items?.length}>Attach</button></div><button type="button" className="jcp-link" onClick={() => setShowCreate(v => !v)}>{showCreate ? "Close template form" : "+ Create checklist template"}</button>
      {showCreate && <form className="jcp-form" onSubmit={saveTemplate}><input value={name} onChange={e => setName(e.target.value)} placeholder="Template name (e.g. Mobile repair)" maxLength={120} required/><input value={category} onChange={e => setCategory(e.target.value)} placeholder="Job category (optional)" maxLength={80}/><textarea value={description} onChange={e => setDescription(e.target.value)} placeholder="Description (optional)" rows={2}/><label>Checklist steps <small>One step per line</small></label><textarea value={itemLines} onChange={e => setItemLines(e.target.value)} rows={5} required/><button type="submit" disabled={busy}>{busy ? "Saving…" : "Save template"}</button></form>}
    </div>}
  </section>;
}
