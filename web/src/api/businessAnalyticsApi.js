const API_URL = "http://127.0.0.1:5001/api/v1";

export async function fetchBusinessAnalytics({ startDate, endDate } = {}) {
    const token = sessionStorage.getItem("bizpilot_access_token");
    const query = new URLSearchParams();
    if (startDate) query.set("start_date", startDate);
    if (endDate) query.set("end_date", endDate);
    const suffix = query.toString() ? `?${query.toString()}` : "";
    const response = await fetch(`${API_URL}/business-analytics/dashboard${suffix}`, {
        headers: {
            Accept: "application/json",
            ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
    });
    const body = await response.json().catch(() => ({}));
    if (!response.ok || body.success === false) {
        throw new Error(body.message || `Analytics request failed (${response.status})`);
    }
    return body.data || {};
}
