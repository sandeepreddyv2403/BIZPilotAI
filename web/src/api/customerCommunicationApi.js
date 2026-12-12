
const API_URL = "http://127.0.0.1:5001/api/v1";

async function communicationRequest(endpoint, options = {}) {
    const token = sessionStorage.getItem("bizpilot_access_token");

    const response = await fetch(`${API_URL}/customer-communications${endpoint}`, {
        ...options,
        headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${token}`,
            ...options.headers,
        },
    });

    const result = await response.json().catch(() => ({}));

    if (!response.ok) {
        throw new Error(
            result.message || result.error || "Customer communication request failed"
        );
    }

    return result;
}

export async function fetchCommunications(filters = {}) {
    const params = new URLSearchParams();

    Object.entries(filters).forEach(([key, value]) => {
        if (value !== undefined && value !== null && value !== "") {
            params.set(key, String(value));
        }
    });

    return communicationRequest(`?${params.toString()}`);
}

export async function fetchCommunication(id) {
    return communicationRequest(`/${id}`);
}

export async function retryCommunication(id) {
    return communicationRequest(`/${id}/retry`, {
        method: "POST",
        body: JSON.stringify({}),
    });
}

export async function fetchCommunicationTemplates(includeInactive = true) {
    const params = new URLSearchParams({
        include_inactive: String(includeInactive),
    });

    return communicationRequest(`/templates?${params.toString()}`);
}

export async function createCommunicationTemplate(payload) {
    return communicationRequest("/templates", {
        method: "POST",
        body: JSON.stringify(payload),
    });
}

export async function updateCommunicationTemplate(id, payload) {
    return communicationRequest(`/templates/${id}`, {
        method: "PUT",
        body: JSON.stringify(payload),
    });
}
