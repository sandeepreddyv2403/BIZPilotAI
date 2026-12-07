
const API_URL = "http://127.0.0.1:5001/api/v1";

export async function authRequest(endpoint, payload) {

    const response = await fetch(
        `${API_URL}${endpoint}`,
        {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(payload)
        }
    );

    const result = await response.json();

    if (!response.ok) {
        throw new Error(
            result.message || "Authentication failed"
        );
    }

    return result;
}

export async function loginUser(identifier, password) {

    const result = await authRequest(
        "/auth/login",
        {
            identifier,
            password
        }
    );

    sessionStorage.setItem(
        "bizpilot_access_token",
        result.data.tokens.access_token
    );

    sessionStorage.setItem(
        "bizpilot_refresh_token",
        result.data.tokens.refresh_token
    );

    return result.data;
}

export async function registerUser(payload) {
    return authRequest("/auth/register", payload);
}

export async function verifyRegistrationOtp(email, otp) {
    const result = await authRequest("/auth/register/verify-email", {
        email,
        otp,
    });

    sessionStorage.setItem(
        "bizpilot_access_token",
        result.data.tokens.access_token
    );
    sessionStorage.setItem(
        "bizpilot_refresh_token",
        result.data.tokens.refresh_token
    );

    return result.data;
}

export async function resendRegistrationOtp(email) {
    return authRequest("/auth/register/resend-otp", { email });
}

export async function getCurrentUser() {

    const token = sessionStorage.getItem(
        "bizpilot_access_token"
    );

    const response = await fetch(
        `${API_URL}/auth/me`,
        {
            headers: {
                Authorization: `Bearer ${token}`
            }
        }
    );

    const result = await response.json();

    if (!response.ok) {
        throw new Error(
            result.message || "Session expired"
        );
    }

    return result.data;
}

export async function logoutUser() {

    const accessToken = sessionStorage.getItem(
        "bizpilot_access_token"
    );

    const refreshToken = sessionStorage.getItem(
        "bizpilot_refresh_token"
    );

    try {

        if (accessToken) {

            await fetch(
                `${API_URL}/auth/logout`,
                {
                    method: "POST",

                    headers: {
                        "Content-Type": "application/json",
                        Authorization: `Bearer ${accessToken}`
                    },

                    body: JSON.stringify({
                        refresh_token: refreshToken
                    })
                }
            );

        }

    } finally {

        sessionStorage.removeItem(
            "bizpilot_access_token"
        );

        sessionStorage.removeItem(
            "bizpilot_refresh_token"
        );

    }

}
