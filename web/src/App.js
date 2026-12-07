import React, { useEffect, useState } from "react";
import axios from "axios";

import AuthPage from "./pages/AuthPage";
import CustomersPage from "./pages/CustomersPage";
import ServiceJobsPage from "./pages/ServiceJobsPage";
import OnSiteVisitsPage from "./pages/OnSiteVisitsPage";
import TechniciansPage from "./pages/TechniciansPage";
import TechnicianActivationPage from "./pages/TechnicianActivationPage";
import TechnicianDashboardPage from "./pages/TechnicianDashboardPage";
import TechnicianExpenseApprovalsPage from "./pages/TechnicianExpenseApprovalsPage";
import InventoryPage from "./pages/InventoryPage";
import {
    getCurrentUser,
    logoutUser
} from "./api/auth";

import "./theme/global.css";

const API_URL = "http://127.0.0.1:5001/api/v1";

const navigation = [
    { id: "dashboard", label: "Dashboard", icon: "▦" },
    { id: "customers", label: "Customers", icon: "♙" },
    { id: "bookings", label: "Bookings", icon: "▣" },
    { id: "jobs", label: "Service Jobs", icon: "⚙" },
    { id: "onsite", label: "On-site Visits", icon: "⌖" },
    { id: "technicians", label: "Technicians", icon: "♧" },
    { id: "expenseApprovals", label: "Expense Approvals", icon: "₹" },
    { id: "payments", label: "Payments", icon: "₹" },
    { id: "assistant", label: "AI Assistant", icon: "✧" },
    { id: "settings", label: "Settings", icon: "⚙" },
    { id: "inventory", label: "Inventory", icon: "▤" },
];

const pageTitles = {
    dashboard: "Dashboard",
    customers: "Customers",
    bookings: "Bookings",
    jobs: "Service Jobs",
    onsite: "On-site Visits",
    technicians: "Technicians",
    expenseApprovals: "Expense Approvals",
    payments: "Payments",
    assistant: "AI Assistant",
    settings: "Settings",
    inventory: "Inventory Management",
};

// Keep activation separate from the authenticated application.
// This also avoids conditional React hooks.
export default function App() {
    if (window.location.pathname === "/technician/activate") {
        return <TechnicianActivationPage />;
    }

    return <AuthenticatedApp />;
}

function AuthenticatedApp() {
    const [backendStatus, setBackendStatus] = useState("Checking...");
    const [profile, setProfile] = useState(null);
    const [activePage, setActivePage] = useState("dashboard");
    const [checkingSession, setCheckingSession] = useState(true);

    useEffect(() => {
        checkSession();
    }, []);

    const checkSession = async () => {
        try {
            const result = await getCurrentUser();
            setProfile(result);
        } catch (error) {
            sessionStorage.removeItem("bizpilot_access_token");
            sessionStorage.removeItem("bizpilot_refresh_token");
        } finally {
            setCheckingSession(false);
        }
    };

    const handleLogout = async () => {
        try {
            await logoutUser();
        } finally {
            sessionStorage.removeItem("bizpilot_access_token");
            sessionStorage.removeItem("bizpilot_refresh_token");
            setProfile(null);
        }
    };

    useEffect(() => {
        axios.get(`${API_URL}/health`)
            .then(response => {
                setBackendStatus(
                    response.data.database || "Connected"
                );
            })
            .catch(() => {
                setBackendStatus("Disconnected");
            });
    }, []);

    if (checkingSession) {
        return (
            <div className="app-loading">
                <div className="loading-mark">B</div>
                <h2>BizPilot AI</h2>
                <p>Preparing your workspace...</p>
            </div>
        );
    }

    if (!profile) {
        return <AuthPage onAuthenticated={setProfile} />;
    }

    // Technicians receive their own workspace.
    // Owner/manager pages are never rendered for technicians.
    if (profile.role === "technician") {
        return (
            <TechnicianDashboardPage
                profile={profile}
                onLogout={handleLogout}
            />
        );
    }

    const businessName =
        profile.business?.business_name || "Your Business";

    const userName =
        profile.user?.full_name || "User";

    const initials = userName
        .split(" ")
        .filter(Boolean)
        .slice(0, 2)
        .map(part => part[0])
        .join("")
        .toUpperCase();

    return (
        <div className="app">

            <aside className="sidebar">

                <div className="brand">
                    <div className="brand-mark">B</div>

                    <div className="brand-copy">
                        <h2>BizPilot <span>AI</span></h2>
                        <p>Business workspace</p>
                    </div>
                </div>

                <div className="sidebar-section-label">
                    WORKSPACE
                </div>

                <nav className="sidebar-nav">
                    {navigation.map(item => {
                        const isActive = activePage === item.id;

                        const isAvailable =
                            item.id === "dashboard" ||
                            item.id === "customers" ||
                            item.id === "jobs" ||
                            item.id === "onsite" ||
                            item.id === "technicians" ||
                            item.id === "inventory" ||
                            item.id === "expenseApprovals";

                        return (
                            <button
                                key={item.id}
                                type="button"
                                className={`nav-item ${isActive ? "active" : ""}`}
                                onClick={() => {
                                    if (isAvailable) {
                                        setActivePage(item.id);
                                    }
                                }}
                                disabled={!isAvailable}
                                title={
                                    isAvailable
                                        ? item.label
                                        : `${item.label} - Coming soon`
                                }
                            >
                                <span className="nav-icon">
                                    {item.icon}
                                </span>

                                <span>{item.label}</span>

                                {!isAvailable && (
                                    <span className="nav-soon">
                                        Soon
                                    </span>
                                )}
                            </button>
                        );
                    })}
                </nav>

                <div className="sidebar-bottom">

                    <div className="system-status">
                        <span
                            className={`status-dot ${
                                backendStatus === "Disconnected"
                                    ? "offline"
                                    : ""
                            }`}
                        />

                        <div>
                            <strong>System status</strong>
                            <small>{backendStatus}</small>
                        </div>
                    </div>

                    <div className="sidebar-footer">
                        BizPilot AI <span>•</span> Business Suite
                    </div>

                </div>

            </aside>

            <main className="main">

                <header className="header">

                    <div className="header-title">
                        <span className="header-breadcrumb">
                            WORKSPACE / {pageTitles[activePage].toUpperCase()}
                        </span>

                        <h1>{pageTitles[activePage]}</h1>
                        <p>Welcome back, {userName}</p>
                    </div>

                    <div className="header-right">

                        <div className="business-chip">
                            <span className="business-avatar">
                                {businessName.charAt(0).toUpperCase()}
                            </span>

                            <span>{businessName}</span>
                        </div>

                        <div className="user-chip">
                            <div className="user-avatar">
                                {initials}
                            </div>

                            <div className="user-info">
                                <strong>{userName}</strong>
                                <small>{profile.role || "Member"}</small>
                            </div>
                        </div>

                        <button
                            type="button"
                            className="logout-btn"
                            onClick={handleLogout}
                        >
                            Logout
                        </button>

                    </div>

                </header>

                <div className="page-content">

                    {activePage === "customers" && (
                        <CustomersPage />
                    )}

                    {activePage === "jobs" && (
                        <ServiceJobsPage />
                    )}

                    {activePage === "onsite" && (
                        <OnSiteVisitsPage />
                    )}

                    {activePage === "technicians" && (
                        <TechniciansPage />
                    )}
                    {activePage === "expenseApprovals" && (
                        <TechnicianExpenseApprovalsPage />
                    )}
                    {activePage === "inventory" && (
                        <InventoryPage />
                    )}

                    {activePage === "dashboard" && (
                        <>
                            <section className="dashboard-welcome">

                                <div>
                                    <span className="dashboard-eyebrow">
                                        YOUR BUSINESS OVERVIEW
                                    </span>

                                    <h2>
                                        Welcome to your workspace.
                                    </h2>

                                    <p>
                                        Manage your customers, repair jobs,
                                        bookings and business operations
                                        from one place.
                                    </p>
                                </div>

                                <div className="welcome-decoration">
                                    <div className="welcome-decoration-inner">
                                        B
                                    </div>
                                </div>

                            </section>

                            <section className="dashboard-section-heading">
                                <div>
                                    <h2>Business overview</h2>
                                    <p>Your workspace at a glance</p>
                                </div>
                            </section>

                            <section className="metrics">

                                {[
                                    {
                                        label: "Total Customers",
                                        icon: "♙",
                                        color: "blue"
                                    },
                                    {
                                        label: "Today's Bookings",
                                        icon: "▣",
                                        color: "purple"
                                    },
                                    {
                                        label: "Active Jobs",
                                        icon: "⚙",
                                        color: "orange"
                                    },
                                    {
                                        label: "Pending Payments",
                                        icon: "₹",
                                        color: "green"
                                    }
                                ].map(item => (
                                    <div
                                        className="metric-card"
                                        key={item.label}
                                    >
                                        <div className={`metric-icon ${item.color}`}>
                                            {item.icon}
                                        </div>

                                        <p>{item.label}</p>
                                        <h2>--</h2>
                                        <span>Awaiting business data</span>
                                    </div>
                                ))}

                            </section>

                            <section className="dashboard-lower">

                                <div className="connection">
                                    <div>
                                        <h3>System connectivity</h3>
                                        <p>
                                            Current application connection status
                                        </p>
                                    </div>

                                    <div className="connection-row">
                                        <span>Backend API</span>
                                        <strong>{backendStatus}</strong>
                                    </div>

                                    <div className="connection-row">
                                        <span>Access role</span>
                                        <strong>{profile.role || "Member"}</strong>
                                    </div>

                                    <div className="connection-row">
                                        <span>Business</span>
                                        <strong>{businessName}</strong>
                                    </div>
                                </div>

                                <div className="quick-access">
                                    <h3>Quick access</h3>
                                    <p>Continue managing your business</p>

                                    <button
                                        type="button"
                                        onClick={() => setActivePage("customers")}
                                    >
                                        <span>♙</span>

                                        <span>
                                            <strong>Manage customers</strong>
                                            <small>
                                                Open your customer directory
                                            </small>
                                        </span>

                                        <span className="quick-arrow">
                                            →
                                        </span>
                                    </button>
                                </div>

                            </section>
                        </>
                    )}

                </div>

            </main>

        </div>
    );
}
