const API_URL = "http://127.0.0.1:5001/api/v1";

async function request(path, options = {}) {
    const token = sessionStorage.getItem("bizpilot_access_token");
    const response = await fetch(`${API_URL}${path}`, {
        ...options,
        headers: {
            ...(options.body ? { "Content-Type": "application/json" } : {}),
            ...(token ? { Authorization: `Bearer ${token}` } : {}),
            ...(options.headers || {}),
        },
    });

    const body = await response.json().catch(() => ({}));
    if (!response.ok || body.success === false) {
        throw new Error(body.message || `Request failed (${response.status})`);
    }
    return body.data || {};
}

export async function fetchWebNotificationPreferences() {
    return request("/notification-preferences");
}

export async function saveWebNotificationPreferences(preferences) {
    return request("/notification-preferences", {
        method: "PUT",
        body: JSON.stringify(preferences),
    });
}
