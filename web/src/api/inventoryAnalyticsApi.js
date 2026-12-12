const API_URL = "http://127.0.0.1:5001/api/v1";

async function request(path) {
    const token = sessionStorage.getItem("bizpilot_access_token");
    const response = await fetch(`${API_URL}${path}`, {
        headers: {
            Accept: "application/json",
            ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
    });
    const body = await response.json().catch(() => ({}));
    if (!response.ok || body.success === false) {
        throw new Error(body.message || `Request failed (${response.status})`);
    }
    return body.data || {};
}

export function fetchInventoryAnalytics({ startDate, endDate }) {
    const params = new URLSearchParams();
    if (startDate) params.set("start_date", startDate);
    if (endDate) params.set("end_date", endDate);
    return request(`/inventory/analytics?${params.toString()}`);
}
