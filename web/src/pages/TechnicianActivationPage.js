import React, { useState } from "react";
import { acceptTechnicianInvitation } from "../api/technicianApi";

export default function TechnicianActivationPage() {
    const params = new URLSearchParams(window.location.search);
    const token = params.get("token") || "";
    const [password, setPassword] = useState("");
    const [confirmPassword, setConfirmPassword] = useState("");
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState("");
    const [done, setDone] = useState(false);

    async function submit(event) {
        event.preventDefault();
        setError("");
        if (!token) return setError("Invitation token is missing. Please open the complete invitation link.");
        if (password !== confirmPassword) return setError("Passwords do not match.");
        setLoading(true);
        try {
            const data = await acceptTechnicianInvitation({ token, password });
            sessionStorage.setItem("bizpilot_access_token", data.tokens.access_token);
            sessionStorage.setItem("bizpilot_refresh_token", data.tokens.refresh_token);
            setDone(true);
            window.location.replace("/");
        } catch (err) {
            setError(err.message || "Unable to activate your account.");
        } finally {
            setLoading(false);
        }
    }

    return <main className="activation-shell"><form className="activation-card" onSubmit={submit}>
        <div className="activation-mark">B</div><span className="activation-kicker">BIZPILOT AI · TEAM ACCESS</span>
        <h1>Activate your technician account</h1>
        <p>Accept your business invitation and create your password to securely access your technician workspace.</p>
        {error && <div className="activation-error">{error}</div>}
        <label>Password<input type="password" minLength={10} required value={password} onChange={e => setPassword(e.target.value)} placeholder="At least 10 characters" /></label>
        <label>Confirm password<input type="password" minLength={10} required value={confirmPassword} onChange={e => setConfirmPassword(e.target.value)} placeholder="Enter password again" /></label>
        <button disabled={loading || done || !token}>{loading ? "Activating…" : "Accept invitation"}</button>
        <small>Use at least 10 characters with uppercase, lowercase and a number.</small>
    </form></main>;
}
