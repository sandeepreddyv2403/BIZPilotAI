const API_URL = "http://127.0.0.1:5001/api/v1";

function headers() {
    return {
        "Content-Type": "application/json",
        Authorization: `Bearer ${sessionStorage.getItem("bizpilot_access_token") || ""}`,
    };
}

async function request(path, options = {}) {
    const response = await fetch(`${API_URL}${path}`, {
        ...options,
        headers: { ...headers(), ...(options.headers || {}) },
    });

    let result;
    try {
        result = await response.json();
    } catch {
        throw new Error("The server returned an invalid response.");
    }

    if (!response.ok || result.success === false) {
        throw new Error(result.error || result.message || `Request failed (${response.status})`);
    }

    return result;
}

function unwrapTechnicians(result) {
    const data = result.data ?? result;
    if (Array.isArray(data)) return data;
    if (Array.isArray(data.technicians)) return data.technicians;
    if (Array.isArray(data.items)) return data.items;
    return [];
}

export async function fetchTechnicians({ search = "", includeInactive = true } = {}) {
    const params = new URLSearchParams();
    if (search.trim()) params.set("search", search.trim());
    if (includeInactive) params.set("include_inactive", "true");
    const result = await request(`/technicians${params.toString() ? `?${params}` : ""}`);
    return unwrapTechnicians(result);
}

export async function addTechnician(payload) {
    const result = await request("/technicians", {
        method: "POST",
        body: JSON.stringify(payload),
    });
    return result.technician || result.data?.technician || result.data || result;
}

export async function updateTechnician(technicianId, payload) {
    const result = await request(`/technicians/${encodeURIComponent(technicianId)}`, {
        method: "PATCH",
        body: JSON.stringify(payload),
    });
    return result.technician || result.data?.technician || result.data || result;
}

export async function addTechnicianSkills(technicianId, skills) {
    const result = await request(`/technicians/${encodeURIComponent(technicianId)}/skills`, {
        method: "POST",
        body: JSON.stringify({ skills }),
    });
    return result.skills || result.data?.skills || result.data || [];
}

export async function removeTechnicianSkill(technicianId, skillId) {
    return request(
        `/technicians/${encodeURIComponent(technicianId)}/skills/${encodeURIComponent(skillId)}`,
        { method: "DELETE" }
    );
}

export async function fetchTechnicianInvitations() {
    const result = await request("/technician-invitations");
    return Array.isArray(result.data) ? result.data : [];
}

export async function inviteTechnician(payload) {
    return request("/technician-invitations", {
        method: "POST",
        body: JSON.stringify(payload),
    });
}

export async function revokeTechnicianInvitation(invitationId) {
    return request(`/technician-invitations/${encodeURIComponent(invitationId)}`, {
        method: "DELETE",
    });
}

export async function acceptTechnicianInvitation(payload) {
    const response = await fetch(`${API_URL}/technician-invitations/accept`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
    });
    const result = await response.json();
    if (!response.ok || result.success === false) {
        throw new Error(result.message || "Unable to activate account");
    }
    return result.data;
}
