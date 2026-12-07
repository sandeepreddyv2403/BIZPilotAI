
import React, { useEffect, useState, useCallback } from "react";
import "./TechnicianDashboardPage.css";
import TechnicianJobsPage from "./TechnicianJobsPage";

const API_URL = "http://127.0.0.1:5001/api/v1";

export default function TechnicianDashboardPage({ profile, onLogout }) {
    const [dashboard, setDashboard] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");
    const [activeTab, setActiveTab] = useState("dashboard");

    const loadDashboard = useCallback(async () => {
        setLoading(true);
        setError("");

        try {
            const token = sessionStorage.getItem("bizpilot_access_token");

            const response = await fetch(
                `${API_URL}/technician/dashboard`,
                {
                    headers: {
                        Authorization: `Bearer ${token}`,
                        "Content-Type": "application/json"
                    }
                }
            );

            const result = await response.json();

            if (!response.ok || !result.success) {
                throw new Error(
                    result.message || "Unable to load technician dashboard"
                );
            }

            setDashboard(result.data);
        } catch (err) {
            setError(err.message || "Something went wrong.");
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        loadDashboard();
    }, [loadDashboard]);

    const userName = profile?.user?.full_name || "Technician";

    const businessName =
        profile?.business?.business_name || "Your Business";

    const summary = dashboard?.summary || {};

    const metrics = [
        {
            label: "Total assigned jobs",
            value: summary.total_jobs ?? 0,
            icon: "▣",
            color: "blue"
        },
        {
            label: "Pending jobs",
            value: summary.pending_jobs ?? 0,
            icon: "◷",
            color: "orange"
        },
        {
            label: "In progress",
            value: summary.in_progress_jobs ?? 0,
            icon: "⚙",
            color: "green"
        },
        {
            label: "Completed jobs",
            value: summary.completed_jobs ?? 0,
            icon: "✓",
            color: "purple"
        }
    ];

    function formatDate(value) {
        if (!value) return "Schedule not specified";

        const date = new Date(value);

        if (Number.isNaN(date.getTime())) return value;

        return date.toLocaleString("en-IN", {
            day: "2-digit",
            month: "short",
            year: "numeric",
            hour: "2-digit",
            minute: "2-digit"
        });
    }

    function renderJob(job, index) {
        const jobId =
            job.job_number ||
            job.job_code ||
            job.id ||
            `Job ${index + 1}`;

        const customer =
            job.customer_name ||
            job.customer?.customer_name ||
            "Customer";

        const device =
            job.device_name ||
            job.product_name ||
            job.service_category ||
            job.title ||
            "Service job";

        return (
            <div className="tech-job-card" key={job.id || index}>
                <div className="tech-job-top">
                    <strong>{jobId}</strong>

                    <span
                        className={`tech-status ${
                            String(job.status || "received")
                                .toLowerCase()
                                .replaceAll("_", "-")
                        }`}
                    >
                        {String(job.status || "Received").replaceAll("_", " ")}
                    </span>
                </div>

                <h4>{device}</h4>

                <p>{customer}</p>

                <small>
                    {formatDate(
                        job.scheduled_visit_at ||
                        job.created_at ||
                        job.updated_at
                    )}
                </small>
            </div>
        );
    }

    // Dedicated technician assigned-jobs screen.
    if (activeTab === "jobs") {
        return (
            <div className="technician-workspace">

                <header className="tech-header">
                    <div className="tech-brand">
                        <div className="tech-brand-mark">B</div>

                        <div>
                            <strong>BizPilot AI</strong>
                            <small>Technician workspace</small>
                        </div>
                    </div>

                    <div className="tech-header-user">
                        <div className="tech-user-avatar">
                            {userName.charAt(0).toUpperCase()}
                        </div>

                        <div className="tech-user-info">
                            <strong>{userName}</strong>
                            <small>Technician</small>
                        </div>

                        <button
                            type="button"
                            onClick={onLogout}
                        >
                            Logout
                        </button>
                    </div>
                </header>

                <main className="tech-main">

                    <div className="tech-jobs-navigation">
                        <button
                            type="button"
                            className="tech-refresh"
                            onClick={() => setActiveTab("dashboard")}
                        >
                            ← Back to dashboard
                        </button>
                    </div>

                    <TechnicianJobsPage />

                </main>
            </div>
        );
    }

    // Main technician dashboard.
    return (
        <div className="technician-workspace">

            <header className="tech-header">
                <div className="tech-brand">
                    <div className="tech-brand-mark">B</div>

                    <div>
                        <strong>BizPilot AI</strong>
                        <small>Technician workspace</small>
                    </div>
                </div>

                <div className="tech-header-user">
                    <div className="tech-user-avatar">
                        {userName.charAt(0).toUpperCase()}
                    </div>

                    <div className="tech-user-info">
                        <strong>{userName}</strong>
                        <small>Technician</small>
                    </div>

                    <button
                        type="button"
                        onClick={onLogout}
                    >
                        Logout
                    </button>
                </div>
            </header>

            <main className="tech-main">

                <section className="tech-welcome">
                    <div>
                        <span>TECHNICIAN WORKSPACE</span>

                        <h1>Welcome back, {userName}!</h1>

                        <p>
                            Here is your assigned work and service schedule.
                        </p>

                        <small>{businessName}</small>
                    </div>

                    <div className="tech-welcome-actions">

                        <button
                            type="button"
                            className="tech-refresh"
                            onClick={() => setActiveTab("jobs")}
                        >
                            My Assigned Jobs →
                        </button>

                        <button
                            type="button"
                            className="tech-refresh"
                            onClick={loadDashboard}
                            disabled={loading}
                        >
                            {loading ? "Loading..." : "↻ Refresh"}
                        </button>

                    </div>
                </section>

                {error && (
                    <div className="tech-error">
                        {error}

                        <button onClick={loadDashboard}>
                            Retry
                        </button>
                    </div>
                )}

                {loading ? (
                    <div className="tech-loading">
                        Loading your work overview...
                    </div>
                ) : dashboard ? (
                    <>

                        <section className="tech-metrics">
                            {metrics.map(metric => (
                                <div
                                    className="tech-metric-card"
                                    key={metric.label}
                                >
                                    <div
                                        className={`tech-metric-icon ${metric.color}`}
                                    >
                                        {metric.icon}
                                    </div>

                                    <p>{metric.label}</p>
                                    <h2>{metric.value}</h2>
                                </div>
                            ))}
                        </section>

                        <section className="tech-visit-summary">
                            <div>
                                <span>TODAY'S ON-SITE VISITS</span>

                                <h2>{summary.today_visits ?? 0}</h2>

                                <p>
                                    Scheduled visits for {dashboard.business_date}
                                </p>
                            </div>

                            <div className="tech-visit-icon">
                                ⌖
                            </div>
                        </section>

                        <section className="tech-content-grid">

                            <div className="tech-panel">
                                <div className="tech-panel-heading">
                                    <div>
                                        <h3>Today's visits</h3>
                                        <p>Your scheduled on-site work</p>
                                    </div>
                                </div>

                                {dashboard.today_visits?.length ? (
                                    dashboard.today_visits.map(renderJob)
                                ) : (
                                    <div className="tech-empty">
                                        No on-site visits scheduled today.
                                    </div>
                                )}
                            </div>

                            <div className="tech-panel">
                                <div className="tech-panel-heading">
                                    <div>
                                        <h3>Upcoming visits</h3>
                                        <p>Next seven days</p>
                                    </div>
                                </div>

                                {dashboard.upcoming_visits?.length ? (
                                    dashboard.upcoming_visits.map(renderJob)
                                ) : (
                                    <div className="tech-empty">
                                        No upcoming visits.
                                    </div>
                                )}
                            </div>

                        </section>

                        <section className="tech-panel tech-recent-panel">

                            <div className="tech-panel-heading">
                                <div>
                                    <h3>Recently updated jobs</h3>
                                    <p>Your latest assigned work</p>
                                </div>

                                <button
                                    type="button"
                                    className="tech-refresh"
                                    onClick={() => setActiveTab("jobs")}
                                >
                                    View all jobs →
                                </button>
                            </div>

                            {dashboard.recent_jobs?.length ? (
                                dashboard.recent_jobs.map(renderJob)
                            ) : (
                                <div className="tech-empty">
                                    No assigned jobs available yet.
                                </div>
                            )}

                        </section>

                    </>
                ) : null}

                <footer className="tech-footer">
                    BizPilot AI · {businessName}

                    {dashboard?.timezone
                        ? ` · ${dashboard.timezone}`
                        : ""}
                </footer>

            </main>
        </div>
    );
}
