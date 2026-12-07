
const API_URL = "http://127.0.0.1:5001/api/v1";

function getHeaders() {
    const token = sessionStorage.getItem("bizpilot_access_token");

    return {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
    };
}

async function apiRequest(path, options = {}) {
    const response = await fetch(`${API_URL}${path}`, {
        ...options,
        headers: {
            ...getHeaders(),
            ...(options.headers || {}),
        },
    });

    let result;

    try {
        result = await response.json();
    } catch {
        throw new Error("The server returned an invalid response");
    }

    if (!response.ok || result.success === false) {
        throw new Error(
            result.message || result.error || `Request failed (${response.status})`
        );
    }

    return result;
}

export async function fetchServiceJobs({
    page = 1,
    perPage = 10,
    search = "",
    status = "all",
    priority = "all",
} = {}) {
    const params = new URLSearchParams({
        page: String(page),
        per_page: String(perPage),
        search,
        status,
        priority,
    });

    const result = await apiRequest(
        `/service-jobs?${params.toString()}`
    );

    return result.data;
}

export async function fetchServiceJob(jobId) {
    const result = await apiRequest(
        `/service-jobs/${encodeURIComponent(jobId)}`
    );

    return result.data;
}

export async function createServiceJob(data) {
    const result = await apiRequest("/service-jobs", {
        method: "POST",
        body: JSON.stringify(data),
    });

    return result.data;
}

export async function updateServiceJob(jobId, data) {
    const result = await apiRequest(
        `/service-jobs/${encodeURIComponent(jobId)}`,
        {
            method: "PATCH",
            body: JSON.stringify(data),
        }
    );

    return result.data;
}

export async function fetchServiceJobHistory(jobId) {
    const result = await apiRequest(
        `/service-jobs/${encodeURIComponent(jobId)}/history`
    );

    return result.data;
}

export async function fetchJobCustomers() {
    const result = await apiRequest("/customers");
    const data = result.data;

    if (Array.isArray(data)) return data;
    if (Array.isArray(data?.customers)) return data.customers;
    if (Array.isArray(data?.items)) return data.items;

    return [];
}

// Normalize technician response formats into:
// [{ id, full_name, is_active }]
export async function fetchJobTechnicians() {
    const result = await apiRequest("/technicians");

    const payload = result?.data ?? result;

    let list = [];

    if (Array.isArray(payload)) {
        list = payload;
    } else if (Array.isArray(payload?.technicians)) {
        list = payload.technicians;
    } else if (Array.isArray(payload?.items)) {
        list = payload.items;
    } else if (Array.isArray(payload?.users)) {
        list = payload.users;
    } else if (Array.isArray(payload?.members)) {
        list = payload.members;
    } else if (Array.isArray(result?.technicians)) {
        list = result.technicians;
    }

    return list
        .map((item) => {
            const user = item?.user || item?.technician || item;

            return {
                ...item,
                id: item?.user_id || user?.id || item?.id,
                full_name:
                    user?.full_name ||
                    item?.full_name ||
                    item?.name ||
                    "",
                is_active:
                    item?.is_active ??
                    user?.is_active ??
                    true,
            };
        })
        .filter((technician) =>
            technician.id &&
            technician.full_name &&
            technician.is_active !== false
        );
}

export async function scheduleOnSiteVisit(jobId, data) {
    const result = await apiRequest(
        `/service-jobs/${encodeURIComponent(jobId)}/visit`,
        {
            method: "PATCH",
            body: JSON.stringify(data),
        }
    );

    return result.job;
}

export async function fetchOnSiteVisitHistory(jobId) {
    const result = await apiRequest(
        `/service-jobs/${encodeURIComponent(jobId)}/visit-history`
    );

    return result.history || [];
}


export async function fetchServiceJobSlaPolicies() {
    const result = await apiRequest("/service-jobs/sla-policies");
    return result.data || [];
}

export async function updateServiceJobSlaPolicies(policies) {
    const result = await apiRequest("/service-jobs/sla-policies", {
        method: "PUT",
        body: JSON.stringify({ policies }),
    });
    return result.data || [];
}

export async function fetchServiceJobSlaSummary() {
    const result = await apiRequest("/service-jobs/sla-summary");
    return result.data || {};
}
export async function fetchTechnicianSuggestions(jobId) {
    const result = await apiRequest(
        `/service-jobs/${encodeURIComponent(jobId)}/assignment/suggestions`
    );

    return result.data?.suggestions || [];
}

export async function assignServiceJobTechnician(jobId, technicianId) {
    const result = await apiRequest(
        `/service-jobs/${encodeURIComponent(jobId)}/assignment`,
        {
            method: "PATCH",
            body: JSON.stringify({
                technician_id: technicianId,
            }),
        }
    );

    return result.data;
}