
const API_URL = "http://127.0.0.1:5001/api/v1";

async function customerRequest(endpoint, options = {}) {

    const token = sessionStorage.getItem(
        "bizpilot_access_token"
    );

    const response = await fetch(`${API_URL}${endpoint}`, {
        ...options,
        headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${token}`,
            ...options.headers
        }
    });

    const result = await response.json();

    if (!response.ok) {
        throw new Error(
            result.message || "Customer request failed"
        );
    }

    return result;
}

export async function fetchCustomers({
    search = "",
    page = 1,
    perPage = 10,
    status = "active"
} = {}) {

    const params = new URLSearchParams({
        search,
        page: String(page),
        per_page: String(perPage),
        status
    });

    return customerRequest(`/customers?${params}`);
}

export async function createCustomer(payload) {

    return customerRequest("/customers", {
        method: "POST",
        body: JSON.stringify(payload)
    });
}

export async function updateCustomer(id, payload) {

    return customerRequest(`/customers/${id}`, {
        method: "PUT",
        body: JSON.stringify(payload)
    });
}

export async function deactivateCustomer(id) {

    return customerRequest(`/customers/${id}`, {
        method: "DELETE"
    });
}

export async function fetchCustomer(id) {

    return customerRequest(`/customers/${id}`);
}
