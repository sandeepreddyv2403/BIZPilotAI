const API_URL = "http://127.0.0.1:5001/api/v1";

export async function fetchJobProfitability({ startDate, endDate } = {}) {
    const token = sessionStorage.getItem("bizpilot_access_token");
    const query = new URLSearchParams();
    if (startDate) query.set("start_date", startDate);
    if (endDate) query.set("end_date", endDate);
    const suffix = query.toString() ? `?${query.toString()}` : "";
    const response = await fetch(`${API_URL}/job-profitability/jobs${suffix}`, {
        headers: { Accept: "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    });
    const body = await response.json().catch(() => ({}));
    if (!response.ok || body.success === false) throw new Error(body.message || `Request failed (${response.status})`);
    return body.data || {};
}
