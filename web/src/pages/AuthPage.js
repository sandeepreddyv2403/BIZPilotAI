
import React, { useState } from "react";

import {
    loginUser,
    registerUser,
    verifyRegistrationOtp,
    resendRegistrationOtp
} from "../api/auth";

export default function AuthPage({ onAuthenticated }) {

    const [register, setRegister] = useState(false);
    const [showPassword, setShowPassword] = useState(false);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState("");
    const [otpStep, setOtpStep] = useState(false);
    const [otp, setOtp] = useState("");
    const [otpEmail, setOtpEmail] = useState("");
    const [resending, setResending] = useState(false);

    const [form, setForm] = useState({
        full_name: "",
        email: "",
        phone: "",
        password: "",
        business_name: "",
        business_phone: "",
        address: ""
    });

    const update = (key, value) => {
        setForm(previous => ({
            ...previous,
            [key]: value
        }));
    };

    const switchMode = () => {
        setRegister(previous => !previous);
        setError("");
        setShowPassword(false);
        setOtpStep(false);
        setOtp("");
    };

    const submit = async (event) => {
        event.preventDefault();
        setError("");
        setLoading(true);

        try {
            if (otpStep) {
                const result = await verifyRegistrationOtp(otpEmail, otp.trim());
                onAuthenticated(result);
                return;
            }

            if (register) {
                if (!form.email.trim()) {
                    setError("An email address is required to verify your owner account.");
                    return;
                }

                await registerUser({
                    ...form,
                    business_type: "repair",
                    preferred_language: "te"
                });

                setOtpEmail(form.email.trim().toLowerCase());
                setOtp("");
                setOtpStep(true);
                return;
            }

            const result = await loginUser(
                form.email.trim(),
                form.password
            );
            onAuthenticated(result);
        } catch (err) {
            setError(err.message || "Something went wrong. Please try again.");
        } finally {
            setLoading(false);
        }
    };

    const handleResendOtp = async () => {
        setError("");
        setResending(true);
        try {
            await resendRegistrationOtp(otpEmail);
        } catch (err) {
            setError(err.message || "Unable to resend verification code.");
        } finally {
            setResending(false);
        }
    };

    const field = (
        key,
        label,
        placeholder,
        type = "text",
        required = false
    ) => (

        <label className="bp-field" htmlFor={`auth-${key}`}>
            <span>{label}</span>

            <input
                id={`auth-${key}`}
                type={type}
                placeholder={placeholder}
                value={form[key]}
                onChange={event => update(key, event.target.value)}
                required={required}
                autoComplete={
                    key === "password"
                        ? register ? "new-password" : "current-password"
                        : key === "email"
                            ? register ? "email" : "username"
                            : key === "full_name"
                                ? "name"
                                : "off"
                }
            />
        </label>
    );

    return (

        <main className="bp-auth-page">

            <section className="bp-auth-brand-panel">

                <div className="bp-auth-brand">

                    <div className="bp-auth-logo">B</div>

                    <div>
                        <strong>BizPilot<span> AI</span></strong>
                        <small>Business management platform</small>
                    </div>

                </div>

                <div className="bp-brand-content">

                    <div className="bp-brand-tag">
                        <span className="bp-brand-dot" />
                        SMARTER BUSINESS. SIMPLER OPERATIONS.
                    </div>

                    <h1>
                        Run your business.
                        <br />
                        <span>We'll help you</span>
                        <br />
                        move forward.
                    </h1>

                    <p>
                        One workspace to manage customers, repair jobs,
                        technicians and payments — with intelligent
                        assistance built in.
                    </p>

                    <div className="bp-feature-list">

                        <div className="bp-feature">
                            <span className="bp-feature-icon">01</span>
                            <div>
                                <strong>Everything in one place</strong>
                                <small>Manage your daily business operations.</small>
                            </div>
                        </div>

                        <div className="bp-feature">
                            <span className="bp-feature-icon">02</span>
                            <div>
                                <strong>Know what is happening</strong>
                                <small>Keep track of jobs, customers and payments.</small>
                            </div>
                        </div>

                        <div className="bp-feature">
                            <span className="bp-feature-icon">03</span>
                            <div>
                                <strong>Built for growing businesses</strong>
                                <small>A flexible workspace that grows with you.</small>
                            </div>
                        </div>

                    </div>

                </div>

                <div className="bp-brand-bottom">
                    <span>BUILT FOR BUSINESS OWNERS</span>
                    <span>© {new Date().getFullYear()} BizPilot AI</span>
                </div>

                <div className="bp-brand-orb bp-brand-orb-one" />
                <div className="bp-brand-orb bp-brand-orb-two" />

            </section>

            <section className="bp-auth-form-panel">

                <div className="bp-auth-mobile-brand">
                    <div className="bp-auth-logo">B</div>
                    <strong>BizPilot<span> AI</span></strong>
                </div>

                <div className="bp-auth-form-wrap">

                    <div className="bp-auth-heading">

                        <div className="bp-auth-eyebrow">
                            {otpStep
                                ? "EMAIL VERIFICATION"
                                : register
                                    ? "GET STARTED"
                                    : "YOUR BUSINESS WORKSPACE"}
                        </div>

                        <h2>
                            {otpStep
                                ? "Verify your email"
                                : register
                                    ? "Create your account"
                                    : "Welcome back"}
                        </h2>

                        <p>
                            {otpStep
                                ? `Enter the 6-digit code sent to ${otpEmail}.`
                                : register
                                    ? "Set up your business workspace in just a few steps."
                                    : "Sign in to continue managing your business."}
                        </p>

                    </div>

                    <form
                        className="bp-auth-form"
                        onSubmit={submit}
                    >

                        {!otpStep && register && (

                            <>

                                <div className="bp-form-section-title">
                                    PERSONAL INFORMATION
                                </div>

                                {field(
                                    "full_name",
                                    "Owner full name",
                                    "Enter your full name",
                                    "text",
                                    true
                                )}

                                {field(
                                    "email",
                                    "Owner email",
                                    "you@example.com",
                                    "email"
                                )}

                                {field(
                                    "phone",
                                    "Owner phone number",
                                    "Enter your phone number",
                                    "tel"
                                )}

                                <div className="bp-form-divider" />

                                <div className="bp-form-section-title">
                                    BUSINESS INFORMATION
                                </div>

                                {field(
                                    "business_name",
                                    "Business name",
                                    "Enter your business name",
                                    "text",
                                    true
                                )}

                                {field(
                                    "business_phone",
                                    "Business contact number",
                                    "Enter business phone number",
                                    "tel",
                                    true
                                )}

                                {field(
                                    "address",
                                    "Business address",
                                    "Enter your business address"
                                )}

                            </>

                        )}

                        {!otpStep && !register && (

                            field(
                                "email",
                                "Email or phone number",
                                "Enter your registered email or phone",
                                "text",
                                true
                            )

                        )}

                        {!otpStep && <label className="bp-field" htmlFor="auth-password">

                            <span>Password</span>

                            <div className="bp-password-wrap">

                                <input
                                    id="auth-password"
                                    type={showPassword ? "text" : "password"}
                                    placeholder="Enter your password"
                                    value={form.password}
                                    onChange={event =>
                                        update("password", event.target.value)
                                    }
                                    autoComplete={
                                        register
                                            ? "new-password"
                                            : "current-password"
                                    }
                                    required
                                />

                                <button
                                    type="button"
                                    className="bp-password-toggle"
                                    onClick={() =>
                                        setShowPassword(previous => !previous)
                                    }
                                    aria-label={
                                        showPassword
                                            ? "Hide password"
                                            : "Show password"
                                    }
                                >
                                    {showPassword ? "Hide" : "Show"}
                                </button>

                            </div>

                        </label>}

                        {otpStep && (
                            <label className="bp-field" htmlFor="auth-otp">
                                <span>6-digit verification code</span>
                                <input
                                    id="auth-otp"
                                    type="text"
                                    inputMode="numeric"
                                    autoComplete="one-time-code"
                                    placeholder="Enter email OTP"
                                    maxLength={6}
                                    pattern="[0-9]{6}"
                                    value={otp}
                                    onChange={event =>
                                        setOtp(event.target.value.replace(/\\D/g, "").slice(0, 6))
                                    }
                                    required
                                />
                            </label>
                        )}

                        {!otpStep && !register && (
                            <div className="bp-auth-options">
                                <span>Secure business access</span>
                                <span className="bp-secure-label">
                                    <span /> Protected session
                                </span>
                            </div>
                        )}

                        {error && (
                            <div className="bp-auth-error" role="alert">
                                <span>!</span>
                                {error}
                            </div>
                        )}

                        <button
                            className="bp-auth-submit"
                            type="submit"
                            disabled={loading}
                        >

                            {loading
                                ? "Please wait..."
                                : otpStep
                                    ? "Verify email and create account"
                                    : register
                                        ? "Send verification code"
                                        : "Sign in to your workspace"}

                            {!loading && (
                                <span aria-hidden="true">→</span>
                            )}

                        </button>

                    </form>

                    {otpStep ? (
                        <div className="bp-auth-switch">
                            Didn't receive the code?
                            <button type="button" onClick={handleResendOtp} disabled={resending || loading}>
                                {resending ? "Sending..." : "Resend OTP"}
                            </button>
                            <button type="button" onClick={() => {
                                setOtpStep(false);
                                setOtp("");
                                setError("");
                            }}>
                                Change email
                            </button>
                        </div>
                    ) : (
                    <div className="bp-auth-switch">

                        {register
                            ? "Already have an account?"
                            : "New to BizPilot AI?"}

                        <button
                            type="button"
                            onClick={switchMode}
                        >
                            {register ? "Sign in" : "Create an account"}
                        </button>

                    </div>
                    )}

                    <div className="bp-auth-legal">
                        By continuing, you agree to use BizPilot AI
                        responsibly and keep your account credentials secure.
                    </div>

                </div>

            </section>

        </main>

    );
}
