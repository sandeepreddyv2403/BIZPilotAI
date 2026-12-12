const API_URL = "http://127.0.0.1:5001/api/v1";

export async function fetchCustomerAnalytics({ startDate, endDate }) {
    const token = sessionStorage.getItem("bizpilot_access_token");
    const params = new URLSearchParams({ start_date: startDate, end_date: endDate });
    const response = await fetch(`${API_URL}/customers/analytics?${params.toString()}`, {
        headers: { ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    });
    const body = await response.json().catch(() => ({}));
    if (!response.ok || body.success === false) {
        throw new Error(body.message || `Customer analytics request failed (${response.status})`);
    }
    return body.data || {};
}
