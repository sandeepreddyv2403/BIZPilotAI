const API_URL = "http://127.0.0.1:5001/api/v1";

export async function fetchTechnicianPerformance({ startDate, endDate }) {
    const token = sessionStorage.getItem("bizpilot_access_token");
    const params = new URLSearchParams();
    if (startDate) params.set("start_date", startDate);
    if (endDate) params.set("end_date", endDate);
    const response = await fetch(`${API_URL}/business-analytics/technician-performance?${params.toString()}`, {
        headers: { Accept: "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    });
    const body = await response.json().catch(() => ({}));
    if (!response.ok || body.success === false) {
        throw new Error(body.message || `Unable to load technician performance (${response.status})`);
    }
    return body.data || {};
}
