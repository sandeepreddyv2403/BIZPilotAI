
const API_URL = "http://127.0.0.1:5001/api/v1";

async function inventoryRequest(endpoint, options = {}) {
    const token = sessionStorage.getItem("bizpilot_access_token");

    const headers = {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...options.headers,
    };

    const response = await fetch(`${API_URL}/inventory${endpoint}`, {
        ...options,
        headers,
    });

    let result;

    try {
        result = await response.json();
    } catch {
        throw new Error("Invalid response received from the server");
    }

    if (!response.ok) {
        throw new Error(
            result.message ||
            result.error ||
            "Inventory request failed"
        );
    }

    return result;
}

function get(endpoint) {
    return inventoryRequest(endpoint);
}

function post(endpoint, payload) {
    return inventoryRequest(endpoint, {
        method: "POST",
        body: JSON.stringify(payload),
    });
}


function patch(endpoint, payload) {
    return inventoryRequest(endpoint, {
        method: "PATCH",
        body: JSON.stringify(payload),
    });
}


// Dashboard
export function fetchInventoryDashboard() {
    return get("/dashboard");
}

// Categories
export function fetchInventoryCategories() {
    return get("/categories");
}

export function createInventoryCategory(payload) {
    return post("/categories", payload);
}

// Suppliers
export function fetchSuppliers() {
    return get("/suppliers");
}

export function createSupplier(payload) {
    return post("/suppliers", payload);
}

// Inventory items
export function fetchInventoryItems(params = {}) {
    const query = new URLSearchParams();

    if (params.search) {
        query.set("search", params.search);
    }

    if (params.low_stock !== undefined) {
        query.set("low_stock", String(params.low_stock));
    }

    const queryString = query.toString();

    return get(`/items${queryString ? `?${queryString}` : ""}`);
}

export function createInventoryItem(payload) {
    return post("/items", payload);
}

// Stock in
export function stockIn(itemId, payload) {
    return post(`/items/${itemId}/stock-in`, payload);
}

// Stock adjustment
export function adjustStock(itemId, payload) {
    return post(`/items/${itemId}/adjust`, payload);
}

// Transactions
export function fetchInventoryTransactions(params = {}) {
    const query = new URLSearchParams();

    Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined && value !== null && value !== "") {
            query.set(key, String(value));
        }
    });

    const queryString = query.toString();

    return get(`/transactions${queryString ? `?${queryString}` : ""}`);
}

// Low stock
export function fetchLowStockItems() {
    return get("/low-stock");
}


// ==========================================
// STOCK REQUESTS
// ==========================================

// Technician: Create stock request
export function createStockRequest(payload) {
    return post("/requests", payload);
}

// Technician: Get my stock requests
export function fetchMyStockRequests() {
    return get("/requests/mine");
}

// Technician: Get one of my stock requests
export function fetchMyStockRequest(requestId) {
    return get(`/requests/mine/${requestId}`);
}

// Owner / Manager: Get all business stock requests
export function fetchBusinessStockRequests(params = {}) {
    const query = new URLSearchParams();

    Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined && value !== null && value !== "") {
            query.set(key, String(value));
        }
    });

    const queryString = query.toString();

    return get(
        `/requests${queryString ? `?${queryString}` : ""}`
    );
}

// Owner / Manager: Get one stock request
export function fetchBusinessStockRequest(requestId) {
    return get(`/requests/${requestId}`);
}

// Owner / Manager: Approve or reject stock request
export function reviewStockRequest(requestId, payload) {
    return patch(`/requests/${requestId}/review`, payload);
}

// Owner / Manager: Issue approved stock
export function issueStockRequest(requestId, payload = {}) {
    return post(`/requests/${requestId}/issue`, payload);
}


// Technician: Read-only inventory parts for stock requests
export function fetchTechnicianRequestableItems(params = {}) {
    const query = new URLSearchParams();

    if (params.search) {
        query.set("search", params.search);
    }

    const queryString = query.toString();

    return get(
        `/technician/items${queryString ? `?${queryString}` : ""}`
    );
}

// Owner / Manager: Detailed low-stock alerts
export function fetchInventoryLowStockAlerts() {
    return get("/alerts/low-stock");
}