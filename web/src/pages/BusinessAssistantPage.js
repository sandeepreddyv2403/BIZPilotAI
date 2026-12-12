
import React, { useEffect, useRef, useState } from "react";
import "./business-assistant.css";

const API_URL = "http://127.0.0.1:5001/api/v1";

const SUGGESTIONS = [
    {
        icon: "◷",
        title: "Pending jobs",
        description: "How many jobs are waiting?",
        question: "How many jobs are pending?"
    },
    {
        icon: "⚠",
        title: "Overdue jobs",
        description: "Which jobs need attention?",
        question: "Show me overdue jobs"
    },
    {
        icon: "⚙",
        title: "Repair progress",
        description: "Understand your repair workload",
        question: "How many jobs are currently in repair?"
    },
    {
        icon: "▦",
        title: "Business summary",
        description: "Get an overview of your business",
        question: "Give me a business summary"
    },
    {
        icon: "📊",
        title: "Daily business report",
        description: "Get your complete business overview",
        question: "Generate my daily business report covering service jobs, customers, inventory, important observations and recommended actions."
    },
];

const formatNumber = (value) => {
    if (typeof value !== "number") return "--";
    return value.toLocaleString("en-IN");
};

function InsightCards({ data }) {
    if (!data) return null;

    const metrics = [
        {
            label: "Total Jobs",
            value: data.total_jobs,
            icon: "▦",
            color: "blue"
        },
        {
            label: "Pending",
            value: data.pending_jobs,
            icon: "◷",
            color: "orange"
        },
        {
            label: "In Repair",
            value: data.in_repair_jobs,
            icon: "⚙",
            color: "purple"
        },
        {
            label: "Completed",
            value: data.completed_jobs,
            icon: "✓",
            color: "green"
        },
        {
            label: "Overdue",
            value: data.overdue_jobs_count,
            icon: "!",
            color: "red"
        }
    ];

    return (
        <div className="ba-insights">
            <div className="ba-insights-heading">
                <div>
                    <strong>Business insights</strong>
                    <span>Based on your current service-job data</span>
                </div>
                <span className="ba-live-label">
                    <i />
                    Live data
                </span>
            </div>

            <div className="ba-insight-grid">
                {metrics.map((item) => (
                    <div
                        className="ba-insight-card"
                        key={item.label}
                    >
                        <div className={`ba-insight-icon ${item.color}`}>
                            {item.icon}
                        </div>

                        <span>{item.label}</span>

                        <strong>
                            {formatNumber(item.value)}
                        </strong>
                    </div>
                ))}
            </div>
        </div>
    );
}


function RecommendationCards({ recommendations }) {
    if (!Array.isArray(recommendations) || recommendations.length === 0) {
        return null;
    }

    const priorityLabel = (priority) => {
        const value = String(priority || "medium").toLowerCase();
        if (value === "high") return "High priority";
        if (value === "low") return "Low priority";
        return "Medium priority";
    };

    return (
        <div className="ba-recommendations">
            <div className="ba-recommendations-heading">
                <div>
                    <strong>AI recommended actions</strong>
                    <span>Read-only suggestions based on your current business data</span>
                </div>
                <span className="ba-recommendations-count">
                    {recommendations.length} {recommendations.length === 1 ? "action" : "actions"}
                </span>
            </div>

            <div className="ba-recommendations-list">
                {recommendations.map((item, index) => (
                    <article
                        className={`ba-recommendation-card ba-priority-${String(item.priority || "medium").toLowerCase()}`}
                        key={item.id || `${item.category || "recommendation"}-${index}`}
                    >
                        <div className="ba-recommendation-topline">
                            <span className="ba-recommendation-category">
                                {String(item.category || "Business").replace(/_/g, " ")}
                            </span>
                            <span className={`ba-recommendation-priority ba-priority-label-${String(item.priority || "medium").toLowerCase()}`}>
                                {priorityLabel(item.priority)}
                            </span>
                        </div>

                        <h4>{item.title || "Suggested action"}</h4>

                        {item.reason && (
                            <p className="ba-recommendation-reason">
                                <strong>Why this matters</strong>
                                {item.reason}
                            </p>
                        )}

                        {item.action && (
                            <p className="ba-recommendation-action">
                                <strong>Suggested next step</strong>
                                {item.action}
                            </p>
                        )}
                    </article>
                ))}
            </div>
        </div>
    );
}

function TypingIndicator() {
    return (
        <div className="ba-message-row assistant-row">
            <div className="ba-message-avatar">B</div>

            <div className="ba-typing">
                <span />
                <span />
                <span />
            </div>
        </div>
    );
}

export default function BusinessAssistantPage({
    businessName = "Your Business",
    userName = "there"
}) {
    const [messages, setMessages] = useState([]);
    const [question, setQuestion] = useState("");
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState("");
    const [lastQuestion, setLastQuestion] = useState("");
    const [language, setLanguage] = useState("en");

    const messagesEndRef = useRef(null);
    const inputRef = useRef(null);

    useEffect(() => {
        messagesEndRef.current?.scrollIntoView({
            behavior: "smooth",
            block: "end"
        });
    }, [messages, loading]);

    const askAssistant = async (questionText) => {
        const cleanQuestion = questionText.trim();

        if (!cleanQuestion || loading) return;

        const userMessage = {
            id: `${Date.now()}-user`,
            role: "user",
            content: cleanQuestion
        };

        setMessages((previous) => [
            ...previous,
            userMessage
        ]);

        setQuestion("");
        setError("");
        setLoading(true);
        setLastQuestion(cleanQuestion);

        try {
            const token = sessionStorage.getItem(
                "bizpilot_access_token"
            );

            if (!token) {
                throw new Error(
                    "Your session has expired. Please log in again."
                );
            }

            const response = await fetch(
                `${API_URL}/business-assistant/ask`,
                {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json",
                        Authorization: `Bearer ${token}`
                    },
                    body: JSON.stringify({
                        question: cleanQuestion,
                        language,
                        // Send only recent chat text; business data is fetched securely by Flask.
                        conversation_history: messages
                            .slice(-10)
                            .map(({ role, content }) => ({ role, content }))
                    })
                }
            );

            const result = await response.json();

            if (!response.ok) {
                throw new Error(
                    result.message ||
                    "Unable to process your question."
                );
            }

            if (!result.success) {
                throw new Error(
                    result.message ||
                    "The assistant could not generate a response."
                );
            }

            const assistantMessage = {
                id: `${Date.now()}-assistant`,
                role: "assistant",
                content: result.answer,
                provider: result.provider || "unknown",
                result: result.result || null
            };

            setMessages((previous) => [
                ...previous,
                assistantMessage
            ]);

        } catch (err) {
            setError(
                err.message ||
                "Something went wrong. Please try again."
            );
        } finally {
            setLoading(false);
            inputRef.current?.focus();
        }
    };

    const handleSubmit = (event) => {
        event.preventDefault();
        askAssistant(question);
    };

    const handleNewChat = () => {
        if (loading) return;

        setMessages([]);
        setQuestion("");
        setError("");
        setLastQuestion("");
        inputRef.current?.focus();
    };

    const handleRetry = () => {
        if (lastQuestion && !loading) {
            askAssistant(lastQuestion);
        }
    };

    const isEmpty = messages.length === 0;

    return (
        <section className="business-assistant-page">

            <div className="ba-topbar">
                <div className="ba-title-group">
                    <div className="ba-title-icon">✧</div>

                    <div>
                        <h2>BizPilot AI Assistant</h2>
                        <p>
                            Your intelligent business operations companion
                        </p>
                    </div>
                </div>

                <div className="ba-topbar-actions">
                    <label className="ba-language-picker">
                        <span>Language</span>
                        <select
                            value={language}
                            onChange={(event) => setLanguage(event.target.value)}
                            disabled={loading}
                            aria-label="AI response language"
                        >
                            <option value="en">English</option>
                            <option value="te">తెలుగు</option>
                        </select>
                    </label>
                    <div className="ba-model-status">
                        <span />
                        Qwen 2.5 · Local AI
                    </div>

                    <button
                        type="button"
                        className="ba-new-chat"
                        onClick={handleNewChat}
                        disabled={loading || isEmpty}
                    >
                        + New chat
                    </button>
                </div>
            </div>

            <div className="ba-workspace">

                <div className="ba-chat-area">

                    {isEmpty ? (
                        <div className="ba-welcome">

                            <div className="ba-welcome-icon">
                                <span>✧</span>
                            </div>

                            <span className="ba-eyebrow">
                                YOUR AI BUSINESS ASSISTANT
                            </span>

                            <h1>
                                Hello, {userName.split(" ")[0]}!
                                <br />
                                <span>How can I help your business today?</span>
                            </h1>

                            <p className="ba-welcome-description">
                                I'm here to help you understand your
                                service operations, monitor job progress
                                and make better business decisions.
                            </p>

                            <div className="ba-business-context">
                                <span className="ba-context-icon">▦</span>

                                <div>
                                    <small>WORKSPACE</small>
                                    <strong>{businessName}</strong>
                                </div>

                                <span className="ba-context-dot" />
                            </div>

                            <div className="ba-suggestions-heading">
                                <strong>What would you like to know?</strong>
                                <span>Choose a suggestion to get started</span>
                            </div>

                            <div className="ba-suggestions">
                                {SUGGESTIONS.map((item) => (
                                    <button
                                        type="button"
                                        className="ba-suggestion-card"
                                        key={item.title}
                                        onClick={() =>
                                            askAssistant(item.question)
                                        }
                                        disabled={loading}
                                    >
                                        <div className="ba-suggestion-icon">
                                            {item.icon}
                                        </div>

                                        <div>
                                            <strong>{item.title}</strong>
                                            <span>{item.description}</span>
                                        </div>

                                        <span className="ba-suggestion-arrow">
                                            →
                                        </span>
                                    </button>
                                ))}
                            </div>

                        </div>
                    ) : (
                        <div className="ba-conversation">

                            <div className="ba-conversation-heading">
                                <span>CONVERSATION</span>
                                <span>
                                    {messages.length} messages
                                </span>
                            </div>

                            {messages.map((message) => (
                                <div
                                    key={message.id}
                                    className={`ba-message-row ${
                                        message.role === "user"
                                            ? "user-row"
                                            : "assistant-row"
                                    }`}
                                >
                                    {message.role === "assistant" && (
                                        <div className="ba-message-avatar">
                                            B
                                        </div>
                                    )}

                                    <div
                                        className={`ba-message-content ${
                                            message.role === "user"
                                                ? "user-message"
                                                : "assistant-message"
                                        }`}
                                    >
                                        <div className="ba-message-meta">
                                            <strong>
                                                {message.role === "user"
                                                    ? "You"
                                                    : "BizPilot AI"}
                                            </strong>

                                            {message.role === "assistant" &&
                                                message.provider && (
                                                    <span className={
                                                        message.provider === "ollama"
                                                            ? "ba-ai-tag"
                                                            : "ba-fallback-tag"
                                                    }>
                                                        {message.provider === "ollama"
                                                            ? "Local AI"
                                                            : "Fallback response"}
                                                    </span>
                                                )}
                                        </div>

                                        <p>{message.content}</p>

                                        {message.role === "assistant" &&
                                            message.result?.data && (
                                                <InsightCards
                                                    data={message.result.data}
                                                />
                                            )}
                                        {message.role === "assistant" &&
                                            Array.isArray(message.result?.data?.ai_recommendations) && (
                                                <RecommendationCards
                                                    recommendations={message.result.data.ai_recommendations}
                                                />
                                            )}
                                    </div>
                                </div>
                            ))}

                            {loading && <TypingIndicator />}

                            <div ref={messagesEndRef} />

                        </div>
                    )}

                    {error && (
                        <div className="ba-error">
                            <span>!</span>

                            <div>
                                <strong>Unable to get a response</strong>
                                <p>{error}</p>
                            </div>

                            <button
                                type="button"
                                onClick={handleRetry}
                                disabled={loading}
                            >
                                Retry
                            </button>
                        </div>
                    )}

                    <div className="ba-composer-wrapper">

                        <form
                            className="ba-composer"
                            onSubmit={handleSubmit}
                        >
                            <textarea
                                ref={inputRef}
                                value={question}
                                onChange={(event) =>
                                    setQuestion(event.target.value)
                                }
                                placeholder="Ask anything about your business..."
                                rows={1}
                                maxLength={500}
                                disabled={loading}
                                onKeyDown={(event) => {
                                    if (
                                        event.key === "Enter" &&
                                        !event.shiftKey
                                    ) {
                                        event.preventDefault();
                                        handleSubmit(event);
                                    }
                                }}
                            />

                            <div className="ba-composer-footer">
                                <span>
                                    Powered by your local AI model
                                </span>

                                <div>
                                    <small>
                                        {question.length}/500
                                    </small>

                                    <button
                                        type="submit"
                                        disabled={
                                            loading ||
                                            !question.trim()
                                        }
                                        aria-label="Send message"
                                    >
                                        {loading ? "..." : "↑"}
                                    </button>
                                </div>
                            </div>
                        </form>

                        <p className="ba-disclaimer">
                            AI responses are generated from available
                            business insights. Verify important decisions
                            against your business records.
                        </p>

                    </div>

                </div>

            </div>

        </section>
    );
}
