"""Deterministic, read-only business recommendations for BizPilot AI."""

def _count(value):
    try:
        return max(int(value or 0), 0)
    except (TypeError, ValueError):
        return 0


def build_ai_recommendations(insights):
    """Build explainable suggestions from already business-scoped insights."""
    if not isinstance(insights, dict):
        return []

    customer = insights.get("customer_insights") or {}
    inventory = insights.get("inventory_insights") or {}
    technician = insights.get("technician_insights") or {}
    technician_summary = technician.get("summary") or {}
    recommendations = []

    overdue_jobs = _count(insights.get("overdue_jobs_count"))
    if overdue_jobs:
        examples = insights.get("overdue_jobs") or []
        sample = ", ".join(
            str(row.get("job_number")) for row in examples[:3]
            if isinstance(row, dict) and row.get("job_number")
        )
        reason = f"{overdue_jobs} open service job(s) are past their expected delivery date."
        if sample:
            reason += f" Examples: {sample}."
        recommendations.append({
            "id": "overdue_jobs_follow_up", "priority": "high",
            "category": "service_operations", "title": "Review overdue service jobs",
            "reason": reason,
            "action": "Check the latest status, identify the blocker and update the customer with a realistic next step.",
            "evidence": {"overdue_jobs_count": overdue_jobs},
        })

    out_of_stock = _count(inventory.get("out_of_stock_items_count"))
    low_stock = _count(inventory.get("low_stock_items_count"))
    if out_of_stock:
        recommendations.append({
            "id": "out_of_stock_review", "priority": "high", "category": "inventory",
            "title": "Check out-of-stock parts",
            "reason": f"{out_of_stock} active inventory item(s) currently have zero or negative stock.",
            "action": "Review whether open repairs need these parts and plan replenishment through your normal purchasing process.",
            "evidence": {"out_of_stock_items_count": out_of_stock},
        })
    if low_stock:
        recommendations.append({
            "id": "low_stock_review", "priority": "medium", "category": "inventory",
            "title": "Review low-stock items",
            "reason": f"{low_stock} active inventory item(s) are at or below their configured minimum stock level.",
            "action": "Review the low-stock list and confirm which items need replenishment.",
            "evidence": {"low_stock_items_count": low_stock},
        })

    pending_jobs = _count(insights.get("pending_jobs"))
    if pending_jobs:
        recommendations.append({
            "id": "pending_jobs_triage", "priority": "medium",
            "category": "service_operations", "title": "Triage pending jobs",
            "reason": f"{pending_jobs} service job(s) are in pending statuses tracked by BizPilot.",
            "action": "Review pending jobs and confirm whether each is awaiting confirmation, parts or another next step.",
            "evidence": {"pending_jobs": pending_jobs},
        })

    overdue_customers = _count(customer.get("customers_with_overdue_jobs"))
    if overdue_customers:
        recommendations.append({
            "id": "overdue_customer_follow_up", "priority": "medium",
            "category": "customer_relationships", "title": "Follow up on customers with delayed jobs",
            "reason": f"{overdue_customers} customer(s) have at least one overdue service job.",
            "action": "Review the associated jobs first, then provide affected customers with a clear status update.",
            "evidence": {"customers_with_overdue_jobs": overdue_customers},
        })

    try:
        pending_expense_amount = float(technician_summary.get("pending_expenses") or 0)
    except (TypeError, ValueError):
        pending_expense_amount = 0
    if pending_expense_amount > 0:
        recommendations.append({
            "id": "pending_technician_expenses", "priority": "low",
            "category": "expense_approvals", "title": "Review pending technician expenses",
            "reason": f"Pending technician expense submissions total ₹{pending_expense_amount:,.2f} in the reporting period.",
            "action": "Open expense approvals and review submissions using your normal approval process.",
            "evidence": {"pending_expenses_amount": round(pending_expense_amount, 2)},
        })

    priority_order = {"high": 0, "medium": 1, "low": 2}
    recommendations.sort(key=lambda item: (
        priority_order.get(item["priority"], 3), item["category"], item["id"]
    ))
    return recommendations[:8]
