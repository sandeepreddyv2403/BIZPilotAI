
import React, { useEffect, useState } from "react";

import {
    fetchCustomers,
    createCustomer,
    updateCustomer,
    deactivateCustomer,
    fetchCustomer
} from "../api/customerApi";

const emptyForm = {
    customer_name: "",
    phone: "",
    email: "",
    address: "",
    notes: ""
};

export default function CustomersPage() {

    const [customers, setCustomers] = useState([]);

    const [pagination, setPagination] = useState({
        page: 1,
        pages: 1,
        total: 0,
        per_page: 10
    });

    const [search, setSearch] = useState("");
    const [status, setStatus] = useState("active");

    const [loading, setLoading] = useState(true);
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState("");
    const [notice, setNotice] = useState("");

    const [modalOpen, setModalOpen] = useState(false);
    const [editingId, setEditingId] = useState(null);
    const [details, setDetails] = useState(null);
    const [form, setForm] = useState(emptyForm);

    const loadCustomers = async (
        page = 1,
        query = search,
        filter = status
    ) => {

        try {

            setLoading(true);
            setError("");

            const result = await fetchCustomers({
                search: query,
                page,
                perPage: 10,
                status: filter
            });

            setCustomers(result.data.customers);

            setPagination(result.data.pagination);

        } catch (err) {

            setError(err.message);

        } finally {

            setLoading(false);

        }
    };

    useEffect(() => {

        const timer = setTimeout(() => {
            loadCustomers(1, search, status);
        }, 350);

        return () => clearTimeout(timer);

    }, [search, status]);

    const openCreate = () => {

        setForm(emptyForm);
        setEditingId(null);
        setError("");
        setModalOpen(true);

    };

    const openEdit = (customer) => {

        setForm({
            customer_name: customer.customer_name || "",
            phone: customer.phone || "",
            email: customer.email || "",
            address: customer.address || "",
            notes: customer.notes || ""
        });

        setEditingId(customer.id);
        setError("");
        setDetails(null);
        setModalOpen(true);

    };

    const saveCustomer = async (event) => {

        event.preventDefault();

        try {

            setSaving(true);
            setError("");

            if (editingId) {

                await updateCustomer(editingId, form);

                setNotice("Customer updated successfully");

            } else {

                await createCustomer(form);

                setNotice("Customer added successfully");

            }

            setModalOpen(false);
            setForm(emptyForm);

            await loadCustomers(1);

        } catch (err) {

            setError(err.message);

        } finally {

            setSaving(false);

        }
    };

    const showDetails = async (id) => {

        try {

            setError("");

            const result = await fetchCustomer(id);

            setDetails(result.data);

        } catch (err) {

            setError(err.message);

        }
    };

    const removeCustomer = async (customer) => {

        const confirmed = window.confirm(
            `Deactivate ${customer.customer_name}?`
        );

        if (!confirmed) return;

        try {

            setError("");

            await deactivateCustomer(customer.id);

            setNotice("Customer deactivated successfully");

            setDetails(null);

            await loadCustomers(1);

        } catch (err) {

            setError(err.message);

        }
    };

    const changePage = (page) => {

        loadCustomers(page);

    };

    const initials = (name) => {

        return name
            .split(" ")
            .filter(Boolean)
            .slice(0, 2)
            .map(part => part[0])
            .join("")
            .toUpperCase();

    };

    return (

        <div className="customers-page">

            <div className="customers-header">

                <div>
                    <div className="eyebrow">
                        BUSINESS MANAGEMENT / CRM
                    </div>

                    <h1>Customers</h1>

                    <p>
                        Build stronger relationships and
                        manage your customer directory.
                    </p>
                </div>

                <button
                    className="primary-btn"
                    onClick={openCreate}
                >
                    <span>＋</span> Add Customer
                </button>

            </div>

            {notice && (

                <div className="customer-notice">
                    {notice}
                    <button onClick={() => setNotice("")}>
                        ×
                    </button>
                </div>

            )}

            {error && (

                <div className="customer-error">
                    {error}
                    <button onClick={() => setError("")}>
                        ×
                    </button>
                </div>

            )}

            <div className="customer-stats">

                <div className="customer-stat-card">
                    <div className="stat-icon blue">♙</div>
                    <div>
                        <span>Total customers</span>
                        <h2>{pagination.total}</h2>
                        <small>Matching your current filter</small>
                    </div>
                </div>

                <div className="customer-stat-card">
                    <div className="stat-icon green">✓</div>
                    <div>
                        <span>Current page</span>
                        <h2>{customers.length}</h2>
                        <small>Customers displayed</small>
                    </div>
                </div>

                <div className="customer-stat-card">
                    <div className="stat-icon purple">▤</div>
                    <div>
                        <span>Total pages</span>
                        <h2>{pagination.pages}</h2>
                        <small>Directory pagination</small>
                    </div>
                </div>

            </div>

            <div className="customer-directory">

                <div className="directory-heading">

                    <div>
                        <h2>Customer directory</h2>
                        <p>
                            View and manage your business customers.
                        </p>
                    </div>

                    <div className="directory-actions">

                        <div className="customer-search">
                            <span>⌕</span>

                            <input
                                value={search}
                                onChange={e => setSearch(e.target.value)}
                                placeholder="Search name, phone or email..."
                            />

                            {search && (
                                <button onClick={() => setSearch("")}>
                                    ×
                                </button>
                            )}
                        </div>

                        <select
                            value={status}
                            onChange={e => setStatus(e.target.value)}
                        >
                            <option value="active">Active</option>
                            <option value="inactive">Inactive</option>
                            <option value="all">All customers</option>
                        </select>

                    </div>

                </div>

                <div className="customer-table-wrapper">

                    <table className="customer-table">

                        <thead>
                            <tr>
                                <th>Customer</th>
                                <th>Phone</th>
                                <th>Email</th>
                                <th>Address</th>
                                <th>Status</th>
                                <th>Actions</th>
                            </tr>
                        </thead>

                        <tbody>

                            {loading ? (

                                <tr>
                                    <td colSpan="6" className="table-message">
                                        Loading customers...
                                    </td>
                                </tr>

                            ) : customers.length === 0 ? (

                                <tr>
                                    <td colSpan="6" className="table-message">
                                        <div className="empty-state">
                                            <div className="empty-icon">♙</div>
                                            <h3>No customers found</h3>
                                            <p>
                                                Add your first customer to get started.
                                            </p>
                                            <button
                                                className="primary-btn"
                                                onClick={openCreate}
                                            >
                                                Add Customer
                                            </button>
                                        </div>
                                    </td>
                                </tr>

                            ) : customers.map(customer => (

                                <tr key={customer.id}>

                                    <td>
                                        <div className="customer-identity">
                                            <div className="customer-avatar">
                                                {initials(customer.customer_name)}
                                            </div>

                                            <div>
                                                <strong>
                                                    {customer.customer_name}
                                                </strong>
                                                <small>
                                                    {customer.id.slice(0, 8).toUpperCase()}
                                                </small>
                                            </div>
                                        </div>
                                    </td>

                                    <td>{customer.phone || "—"}</td>

                                    <td>{customer.email || "—"}</td>

                                    <td className="address-cell">
                                        {customer.address || "—"}
                                    </td>

                                    <td>
                                        <span className={
                                            `status-pill ${
                                                customer.is_active
                                                    ? "active"
                                                    : "inactive"
                                            }`
                                        }>
                                            {customer.is_active
                                                ? "Active"
                                                : "Inactive"}
                                        </span>
                                    </td>

                                    <td>
                                        <div className="customer-actions">

                                            <button
                                                title="View customer"
                                                onClick={() => showDetails(customer.id)}
                                            >
                                                View
                                            </button>

                                            <button
                                                title="Edit customer"
                                                onClick={() => openEdit(customer)}
                                            >
                                                Edit
                                            </button>

                                            {customer.is_active && (
                                                <button
                                                    className="danger-action"
                                                    title="Deactivate customer"
                                                    onClick={() => removeCustomer(customer)}
                                                >
                                                    Deactivate
                                                </button>
                                            )}

                                        </div>
                                    </td>

                                </tr>

                            ))}

                        </tbody>

                    </table>

                </div>

                <div className="customer-pagination">

                    <span>
                        Showing {customers.length} of {pagination.total} customers
                    </span>

                    <div>

                        <button
                            disabled={pagination.page <= 1 || loading}
                            onClick={() => changePage(pagination.page - 1)}
                        >
                            Previous
                        </button>

                        <span>
                            {pagination.page} / {Math.max(pagination.pages, 1)}
                        </span>

                        <button
                            disabled={
                                pagination.page >= pagination.pages ||
                                loading
                            }
                            onClick={() => changePage(pagination.page + 1)}
                        >
                            Next
                        </button>

                    </div>

                </div>

            </div>

            {modalOpen && (

                <div
                    className="customer-modal-overlay"
                    onMouseDown={e => {
                        if (e.target === e.currentTarget) {
                            setModalOpen(false);
                        }
                    }}
                >

                    <div className="customer-modal">

                        <div className="modal-heading">

                            <div>
                                <span className="eyebrow">
                                    CUSTOMER MANAGEMENT
                                </span>

                                <h2>
                                    {editingId
                                        ? "Edit customer"
                                        : "Add new customer"}
                                </h2>

                                <p>
                                    Enter the customer's contact information.
                                </p>
                            </div>

                            <button
                                className="modal-close"
                                onClick={() => setModalOpen(false)}
                            >
                                ×
                            </button>

                        </div>

                        <form onSubmit={saveCustomer}>

                            <label>
                                Customer name *
                                <input
                                    required
                                    maxLength="150"
                                    value={form.customer_name}
                                    onChange={e => setForm({
                                        ...form,
                                        customer_name: e.target.value
                                    })}
                                    placeholder="Enter full name"
                                />
                            </label>

                            <label>
                                Phone number
                                <input
                                    type="tel"
                                    value={form.phone}
                                    onChange={e => setForm({
                                        ...form,
                                        phone: e.target.value
                                    })}
                                    placeholder="+91 98765 43210"
                                />
                            </label>

                            <label>
                                Email address
                                <input
                                    type="email"
                                    value={form.email}
                                    onChange={e => setForm({
                                        ...form,
                                        email: e.target.value
                                    })}
                                    placeholder="customer@example.com"
                                />
                            </label>

                            <label>
                                Address
                                <textarea
                                    rows="3"
                                    value={form.address}
                                    onChange={e => setForm({
                                        ...form,
                                        address: e.target.value
                                    })}
                                    placeholder="Customer address"
                                />
                            </label>

                            <label>
                                Notes
                                <textarea
                                    rows="3"
                                    value={form.notes}
                                    onChange={e => setForm({
                                        ...form,
                                        notes: e.target.value
                                    })}
                                    placeholder="Additional information"
                                />
                            </label>

                            <div className="modal-footer">

                                <button
                                    type="button"
                                    className="secondary-btn"
                                    onClick={() => setModalOpen(false)}
                                >
                                    Cancel
                                </button>

                                <button
                                    type="submit"
                                    className="primary-btn"
                                    disabled={saving}
                                >
                                    {saving
                                        ? "Saving..."
                                        : editingId
                                            ? "Save Changes"
                                            : "Create Customer"}
                                </button>

                            </div>

                        </form>

                    </div>

                </div>

            )}

            {details && (

                <div className="customer-modal-overlay">

                    <div className="customer-modal details-modal">

                        <div className="modal-heading">

                            <div>
                                <span className="eyebrow">
                                    CUSTOMER PROFILE
                                </span>
                                <h2>Customer details</h2>
                            </div>

                            <button
                                className="modal-close"
                                onClick={() => setDetails(null)}
                            >
                                ×
                            </button>

                        </div>

                        <div className="profile-banner">

                            <div className="customer-avatar large">
                                {initials(details.customer_name)}
                            </div>

                            <div>
                                <h2>{details.customer_name}</h2>
                                <span className={
                                    `status-pill ${
                                        details.is_active
                                            ? "active"
                                            : "inactive"
                                    }`
                                }>
                                    {details.is_active ? "Active" : "Inactive"}
                                </span>
                            </div>

                        </div>

                        <div className="profile-fields">

                            <div>
                                <span>Phone number</span>
                                <strong>{details.phone || "—"}</strong>
                            </div>

                            <div>
                                <span>Email address</span>
                                <strong>{details.email || "—"}</strong>
                            </div>

                            <div>
                                <span>Address</span>
                                <strong>{details.address || "—"}</strong>
                            </div>

                            <div>
                                <span>Notes</span>
                                <strong>{details.notes || "—"}</strong>
                            </div>

                        </div>

                        <div className="modal-footer">

                            <button
                                className="secondary-btn"
                                onClick={() => setDetails(null)}
                            >
                                Close
                            </button>

                            <button
                                className="primary-btn"
                                onClick={() => openEdit(details)}
                            >
                                Edit Customer
                            </button>

                        </div>

                    </div>

                </div>

            )}

        </div>

    );

}
