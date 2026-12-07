import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
    inviteTechnician,
    fetchTechnicianInvitations,
    revokeTechnicianInvitation,
    addTechnicianSkills,
    fetchTechnicians,
    removeTechnicianSkill,
    updateTechnician,
} from "../api/technicianApi";
import "./TechniciansPage.css";

function initials(name = "Technician") {
    return name.split(" ").filter(Boolean).slice(0, 2).map((part) => part[0]).join("").toUpperCase();
}

export default function TechniciansPage() {
    const [technicians, setTechnicians] = useState([]);
    const [search, setSearch] = useState("");
    const [showInactive, setShowInactive] = useState(true);
    const [loading, setLoading] = useState(true);
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState("");
    const [success, setSuccess] = useState("");
    const [showAdd, setShowAdd] = useState(false);
    const [selected, setSelected] = useState(null);
    const [email, setEmail] = useState("");
    const [fullName, setFullName] = useState("");
    const [phone, setPhone] = useState("");
    const [invitations, setInvitations] = useState([]);
    const [initialSkills, setInitialSkills] = useState("");
    const [skillInput, setSkillInput] = useState("");

    const loadTechnicians = useCallback(async () => {
        setLoading(true);
        setError("");
        try {
            const rows = await fetchTechnicians({ search, includeInactive: showInactive });
            setTechnicians(rows);
            try { setInvitations(await fetchTechnicianInvitations()); } catch (_) { /* invitation endpoint may be unavailable until backend migration */ }
        } catch (err) {
            setError(err.message || "Unable to load technicians.");
        } finally {
            setLoading(false);
        }
    }, [search, showInactive]);

    useEffect(() => { loadTechnicians(); }, [loadTechnicians]);

    const activeCount = useMemo(
        () => technicians.filter((item) => item.membership_active && item.is_active).length,
        [technicians]
    );
    const inactiveCount = technicians.length - activeCount;
    const skillCount = useMemo(
        () => technicians.reduce((total, item) => total + (item.skills || []).length, 0),
        [technicians]
    );

    async function handleAdd(event) {
        event.preventDefault();
        setSaving(true);
        setError("");
        setSuccess("");
        try {
            const skills = initialSkills.split(",").map((value) => value.trim()).filter(Boolean);
            const result = await inviteTechnician({ full_name: fullName.trim(), email: email.trim(), phone: phone.trim() || null, skills });
            setEmail("");
            setFullName("");
            setPhone("");
            setInitialSkills("");
            setShowAdd(false);
            setSuccess(result.message || "Technician invitation created.");
            await loadTechnicians();
        } catch (err) {
            setError(err.message || "Unable to add technician.");
        } finally {
            setSaving(false);
        }
    }

    async function toggleActive(technician) {
        const nextValue = !technician.membership_active;
        const confirmation = nextValue
            ? `Reactivate ${technician.full_name} in this business?`
            : `Deactivate ${technician.full_name}? Active assigned jobs must be reassigned first.`;
        if (!window.confirm(confirmation)) return;
        setSaving(true);
        setError("");
        setSuccess("");
        try {
            await updateTechnician(technician.id, { is_active: nextValue });
            setSuccess(nextValue ? "Technician reactivated." : "Technician deactivated.");
            await loadTechnicians();
            if (selected?.id === technician.id) {
                setSelected((current) => current ? { ...current, membership_active: nextValue } : current);
            }
        } catch (err) {
            setError(err.message || "Unable to update technician.");
        } finally {
            setSaving(false);
        }
    }

    async function handleAddSkill(event) {
        event.preventDefault();
        if (!selected || !skillInput.trim()) return;
        setSaving(true);
        setError("");
        try {
            await addTechnicianSkills(selected.id, [skillInput.trim()]);
            setSkillInput("");
            const refreshed = await fetchTechnicians({ search, includeInactive: showInactive });
            setTechnicians(refreshed);
            setSelected(refreshed.find((item) => item.id === selected.id) || null);
            setSuccess("Technician skill added.");
        } catch (err) {
            setError(err.message || "Unable to add skill.");
        } finally {
            setSaving(false);
        }
    }

    async function handleRemoveSkill(skill) {
        if (!selected) return;
        setSaving(true);
        setError("");
        try {
            await removeTechnicianSkill(selected.id, skill.id);
            const refreshed = await fetchTechnicians({ search, includeInactive: showInactive });
            setTechnicians(refreshed);
            setSelected(refreshed.find((item) => item.id === selected.id) || null);
            setSuccess("Technician skill removed.");
        } catch (err) {
            setError(err.message || "Unable to remove skill.");
        } finally {
            setSaving(false);
        }
    }

    return (
        <div className="tech-page">
            <div className="tech-heading">
                <div>
                    <span className="tech-eyebrow">TEAM & FIELD OPERATIONS</span>
                    <h1>Technicians</h1>
                    <p>Manage your service team, skills and business access.</p>
                </div>
                <button type="button" className="tech-primary" onClick={() => { setError(""); setShowAdd(true); }}>
                    <span>＋</span> Add technician
                </button>
            </div>

            {error && <div className="tech-alert error">{error}<button type="button" onClick={() => setError("")}>×</button></div>}
            {success && <div className="tech-alert success">{success}<button type="button" onClick={() => setSuccess("")}>×</button></div>}

            <section className="tech-stats">
                <article><span>Technicians shown</span><strong>{technicians.length}</strong><small>Matching your filters</small></article>
                <article><span>Active technicians</span><strong>{activeCount}</strong><small>Can receive new assignments</small></article>
                <article><span>Inactive memberships</span><strong>{inactiveCount}</strong><small>Not currently available</small></article>
                <article><span>Skills recorded</span><strong>{skillCount}</strong><small>Across the displayed team</small></article>
            </section>

            {invitations.length > 0 && <section className="tech-panel" style={{ marginBottom: 18 }}>
                <div className="tech-toolbar"><div><h2>Pending invitations</h2><p>Track technician access requests sent by your business.</p></div></div>
                <div className="tech-table-wrap"><table className="tech-table"><thead><tr><th>Technician</th><th>Email</th><th>Status</th><th>Expires</th><th></th></tr></thead><tbody>{invitations.filter(item => item.status === "pending").map(item => <tr key={item.id}><td>{item.full_name}</td><td>{item.email}</td><td><span className="tech-status inactive"><i />Pending</span></td><td>{new Date(item.expires_at).toLocaleString()}</td><td><button type="button" className="tech-secondary" disabled={saving} onClick={async () => { try { await revokeTechnicianInvitation(item.id); setSuccess("Invitation revoked."); await loadTechnicians(); } catch (err) { setError(err.message); } }}>Revoke</button></td></tr>)}</tbody></table></div>
            </section>}

            <section className="tech-panel">
                <div className="tech-toolbar">
                    <div><h2>Your service team</h2><p>Invite technicians by email. They can activate a new account or join with an existing BizPilot account.</p></div>
                    <div className="tech-filters">
                        <input type="search" placeholder="Search name, email or phone" value={search} onChange={(event) => setSearch(event.target.value)} />
                        <label className="tech-toggle"><input type="checkbox" checked={showInactive} onChange={(event) => setShowInactive(event.target.checked)} /> Show inactive</label>
                    </div>
                </div>

                {loading ? <div className="tech-empty">Loading technicians…</div> : technicians.length === 0 ? (
                    <div className="tech-empty"><div className="tech-empty-icon">♧</div><strong>No technicians found</strong><p>Add an existing BizPilot user to start assigning service jobs.</p></div>
                ) : (
                    <div className="tech-table-wrap">
                        <table className="tech-table">
                            <thead><tr><th>TECHNICIAN</th><th>CONTACT</th><th>SKILLS</th><th>BUSINESS ACCESS</th><th>ADDED</th><th></th></tr></thead>
                            <tbody>{technicians.map((technician) => {
                                const active = technician.membership_active && technician.is_active;
                                return <tr key={technician.id}>
                                    <td><div className="tech-person"><span className="tech-avatar">{initials(technician.full_name)}</span><div><strong>{technician.full_name}</strong><small>{technician.role}</small></div></div></td>
                                    <td><strong>{technician.email || "—"}</strong><small>{technician.phone || "No phone added"}</small></td>
                                    <td><div className="tech-skill-list">{(technician.skills || []).slice(0, 3).map((skill) => <span key={skill.id}>{skill.skill_name}</span>)}{(technician.skills || []).length > 3 && <small>+{technician.skills.length - 3} more</small>}{!(technician.skills || []).length && <small>No skills added</small>}</div></td>
                                    <td><span className={`tech-status ${active ? "active" : "inactive"}`}><i />{active ? "Active" : "Inactive"}</span></td>
                                    <td>{technician.created_at ? new Date(technician.created_at).toLocaleDateString("en-IN") : "—"}</td>
                                    <td><div className="tech-row-actions"><button type="button" onClick={() => { setSelected(technician); setSkillInput(""); }}>Manage</button><button type="button" disabled={saving} onClick={() => toggleActive(technician)}>{active ? "Deactivate" : "Activate"}</button></div></td>
                                </tr>;
                            })}</tbody>
                        </table>
                    </div>
                )}
            </section>

            {showAdd && <div className="tech-overlay" onMouseDown={(event) => { if (event.target === event.currentTarget) setShowAdd(false); }}>
                <form className="tech-modal" onSubmit={handleAdd}>
                    <div className="tech-modal-head"><div><span className="tech-eyebrow">TEAM ACCESS</span><h2>Invite technician</h2><p>Send a secure, time-limited activation link by email.</p></div><button type="button" className="tech-close" onClick={() => setShowAdd(false)}>×</button></div>
                    <label className="tech-field">Full name<input required maxLength={150} value={fullName} onChange={(event) => setFullName(event.target.value)} placeholder="Technician name" /></label>
                    <label className="tech-field">Email address<input type="email" required value={email} onChange={(event) => setEmail(event.target.value)} placeholder="technician@example.com" /></label>
                    <label className="tech-field">Phone number <span className="tech-optional">Optional</span><input value={phone} onChange={(event) => setPhone(event.target.value)} placeholder="+91 98765 43210" /></label>
                    <label className="tech-field">Skills <span className="tech-optional">Optional · comma separated</span><input value={initialSkills} onChange={(event) => setInitialSkills(event.target.value)} placeholder="AC repair, Refrigerator, Installation" /></label>
                    <div className="tech-note">The invitation grants access to this business only. Existing accounts keep their password and other business memberships.</div>
                    <div className="tech-modal-actions"><button type="button" className="tech-secondary" onClick={() => setShowAdd(false)}>Cancel</button><button type="submit" className="tech-primary" disabled={saving}>{saving ? "Sending…" : "Send invitation"}</button></div>
                </form>
            </div>}

            {selected && <div className="tech-overlay" onMouseDown={(event) => { if (event.target === event.currentTarget) setSelected(null); }}>
                <section className="tech-modal tech-detail-modal">
                    <div className="tech-modal-head"><div className="tech-detail-person"><span className="tech-avatar large">{initials(selected.full_name)}</span><div><span className="tech-eyebrow">TECHNICIAN PROFILE</span><h2>{selected.full_name}</h2><p>{selected.email} · {selected.phone || "No phone added"}</p></div></div><button type="button" className="tech-close" onClick={() => setSelected(null)}>×</button></div>
                    <div className="tech-detail-status"><span>Business membership</span><span className={`tech-status ${selected.membership_active && selected.is_active ? "active" : "inactive"}`}><i />{selected.membership_active && selected.is_active ? "Active" : "Inactive"}</span></div>
                    <div className="tech-skills-heading"><div><h3>Skills & specialties</h3><p>Used to help managers choose the right technician for a job.</p></div></div>
                    <form className="tech-add-skill" onSubmit={handleAddSkill}><input value={skillInput} onChange={(event) => setSkillInput(event.target.value)} placeholder="Add a skill, e.g. AC servicing" maxLength={100} /><button type="submit" disabled={saving || !skillInput.trim()}>Add skill</button></form>
                    <div className="tech-detail-skills">{(selected.skills || []).length ? selected.skills.map((skill) => <span key={skill.id}>{skill.skill_name}<button type="button" aria-label={`Remove ${skill.skill_name}`} disabled={saving} onClick={() => handleRemoveSkill(skill)}>×</button></span>) : <p>No skills have been added yet.</p>}</div>
                    <div className="tech-modal-actions"><button type="button" className="tech-secondary" onClick={() => setSelected(null)}>Close</button><button type="button" className="tech-primary" disabled={saving} onClick={() => toggleActive(selected)}>{selected.membership_active ? "Deactivate technician" : "Reactivate technician"}</button></div>
                </section>
            </div>}
        </div>
    );
}
