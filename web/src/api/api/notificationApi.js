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
    return body;
}

export async function fetchWebNotifications() {
    const [listResult, countResult] = await Promise.all([
        request("/notifications?status=all&page=1&per_page=8"),
        request("/notifications/unread-count"),
    ]);
    const data = listResult.data;
    const notifications = Array.isArray(data) ? data : (data?.items || data?.notifications || []);
    const unread = countResult.unread_count ?? countResult.data?.unread_count ?? countResult.data?.count ?? 0;
    return { notifications, unreadCount: Number(unread || 0) };
}

export async function markWebNotificationRead(id) {
    return request(`/notifications/${encodeURIComponent(id)}/read`, { method: "PATCH" });
}

export async function markAllWebNotificationsRead() {
    return request("/notifications/read-all", { method: "PATCH" });
}


export async function fetchWebNotificationPage({ status = "all", page = 1, perPage = 20, search = "" } = {}) {
    const params = new URLSearchParams({
        status,
        page: String(page),
        per_page: String(perPage),
    });
    if (search.trim()) params.set("search", search.trim());

    const result = await request(`/notifications?${params.toString()}`);
    const payload = result.data;
    const notifications = Array.isArray(payload)
        ? payload
        : (payload?.items || payload?.notifications || payload?.data || []);
    return {
        notifications,
        pagination: result.pagination || payload?.pagination || {
            page, per_page: perPage, total: notifications.length, pages: 1
        },
        unreadCount: Number(result.unread_count ?? payload?.unread_count ?? 0),
    };
}
