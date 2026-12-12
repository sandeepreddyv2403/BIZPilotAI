from flask import Blueprint, request, jsonify, g, current_app

from app.middleware.auth_required import business_required
from app.services.business_insights_service import get_business_job_insights
from app.services.ollama_service import generate_business_answer
from app.services.customer_insights_service import (
    get_business_customer_insights,
)
from app.services.inventory_insights_service import (
    get_business_inventory_insights,
)

business_assistant_bp = Blueprint("business_assistant", __name__)


def sanitize_conversation_history(raw_history):
    """Accept only a small list of plain user/assistant messages."""
    if not isinstance(raw_history, list):
        return []

    cleaned = []
    for item in raw_history[-10:]:
        if not isinstance(item, dict):
            continue
        role = item.get("role")
        content = item.get("content")
        if role not in ("user", "assistant") or not isinstance(content, str):
            continue
        content = content.strip()
        if content:
            cleaned.append({"role": role, "content": content[:2000]})
    return cleaned



def generate_fallback_answer(
    question,
    insights,
    customer_insights=None,
):
    question = question.lower().strip()

    inventory = insights.get("inventory_insights", {})
    customers = customer_insights or {}

    # --------------------------------------------------
    # 1. DAILY BUSINESS REPORT - CHECK THIS FIRST
    # --------------------------------------------------
    report_keywords = [
        "daily business report",
        "business report",
        "complete business report",
        "full business report",
        "daily report",
        "generate report",
    ]

    if any(word in question for word in report_keywords):

        total_jobs = insights.get("total_jobs", 0)
        pending_jobs = insights.get("pending_jobs", 0)
        repair_jobs = insights.get("in_repair_jobs", 0)
        completed_jobs = insights.get("completed_jobs", 0)
        overdue_jobs = insights.get("overdue_jobs_count", 0)

        total_customers = customers.get("total_customers", 0)
        active_customers = customers.get("active_customers", 0)
        repeat_customers = customers.get("repeat_customers_count", 0)
        overdue_customers = customers.get(
            "customers_with_overdue_jobs", 0
        )

        total_items = inventory.get("total_items", 0)
        total_units = inventory.get("total_units_in_stock", 0)
        low_stock = inventory.get("low_stock_items_count", 0)
        out_of_stock = inventory.get("out_of_stock_items_count", 0)
        inventory_value = inventory.get(
            "inventory_value_at_purchase_price", 0
        )

        stock_issued = inventory.get(
            "stock_issued_last_30_days", 0
        )

        observations = []
        recommendations = []

        if overdue_jobs > 0:
            observations.append(
                f"{overdue_jobs} service jobs are overdue."
            )
            recommendations.append(
                "Review overdue jobs and prioritize customer follow-ups."
            )

        if pending_jobs > 0:
            observations.append(
                f"{pending_jobs} jobs are currently pending."
            )
            recommendations.append(
                "Review pending jobs and confirm their next steps."
            )

        if low_stock > 0:
            observations.append(
                f"{low_stock} inventory items are below their minimum stock level."
            )
            recommendations.append(
                "Review low-stock items and plan replenishment where needed."
            )

        if out_of_stock > 0:
            observations.append(
                f"{out_of_stock} inventory items are out of stock."
            )
            recommendations.append(
                "Check out-of-stock parts that may affect ongoing repairs."
            )

        if not observations:
            observations.append(
                "No overdue jobs or low/out-of-stock alerts were reported "
                "in the available business data."
            )

        if not recommendations:
            recommendations.append(
                "Continue monitoring service jobs, customer activity "
                "and inventory levels."
            )

        observation_text = "\n".join(
            f"- {item}" for item in observations
        )

        recommendation_text = "\n".join(
            f"- {item}" for item in recommendations
        )

        return f"""
DAILY BUSINESS REPORT

1. BUSINESS OVERVIEW
- Total service jobs: {total_jobs}
- Pending jobs: {pending_jobs}
- Jobs in repair: {repair_jobs}
- Completed jobs: {completed_jobs}
- Overdue jobs: {overdue_jobs}

2. CUSTOMER OVERVIEW
- Registered customers: {total_customers}
- Active customers: {active_customers}
- Repeat customers: {repeat_customers}
- Customers with overdue jobs: {overdue_customers}

3. INVENTORY OVERVIEW
- Active inventory items: {total_items}
- Total units in stock: {total_units}
- Low-stock items: {low_stock}
- Out-of-stock items: {out_of_stock}
- Inventory value at purchase price: ₹{inventory_value:,.2f}
- Stock issued in the last 30 days: {stock_issued}

4. IMPORTANT OBSERVATIONS
{observation_text}

5. RECOMMENDED ACTIONS
{recommendation_text}

Note: This report is based on currently available business data.
Recommendations are suggestions only; no business records were changed.
"""

    # --------------------------------------------------
    # 2. INVENTORY QUESTIONS
    # --------------------------------------------------
    inventory_keywords = [
        "inventory",
        "stock",
        "spare part",
        "spare parts",
        "restock",
        "restocking",
        "out of stock",
        "low stock",
    ]

    if any(word in question for word in inventory_keywords):

        if any(word in question for word in [
            "out of stock", "unavailable", "zero stock"
        ]):
            return (
                f"You currently have "
                f"{inventory.get('out_of_stock_items_count', 0)} "
                f"out-of-stock inventory items."
            )

        if any(word in question for word in [
            "low stock", "running low", "below minimum"
        ]):
            return (
                f"You currently have "
                f"{inventory.get('low_stock_items_count', 0)} "
                f"low-stock items that need attention."
            )

        if any(word in question for word in [
            "most used", "frequently used", "consumption"
        ]):
            items = inventory.get(
                "most_used_items_last_30_days", []
            )

            if not items:
                return (
                    "No stock-out usage transactions were recorded "
                    "in the last 30 days."
                )

            names = ", ".join(
                item["part_name"] for item in items[:5]
            )

            return (
                "Your most-used inventory items in the last 30 days include: "
                f"{names}."
            )

        if any(word in question for word in [
            "value", "worth", "valuation"
        ]):
            value = inventory.get(
                "inventory_value_at_purchase_price", 0
            )

            return (
                "Your current inventory value at purchase price is "
                f"₹{value:,.2f}."
            )

        if any(word in question for word in [
            "summary", "overview", "total", "how many"
        ]):
            return (
                f"You have {inventory.get('total_items', 0)} active inventory items, "
                f"{inventory.get('total_units_in_stock', 0)} total units, "
                f"{inventory.get('low_stock_items_count', 0)} low-stock items, "
                f"and {inventory.get('out_of_stock_items_count', 0)} "
                "out-of-stock items."
            )

        return (
            "I can help you understand stock levels, low-stock alerts, "
            "out-of-stock items, inventory value and recent stock usage."
        )

    # --------------------------------------------------
    # 3. CUSTOMER QUESTIONS
    # --------------------------------------------------
    if "customer" in question:

        if any(word in question for word in [
            "repeat", "multiple", "returning"
        ]):
            return (
                f"You have "
                f"{customers.get('repeat_customers_count', 0)} "
                f"customers with multiple service jobs."
            )

        if any(word in question for word in [
            "overdue", "delayed", "late"
        ]):
            return (
                f"You have "
                f"{customers.get('customers_with_overdue_jobs', 0)} "
                f"customers with overdue jobs."
            )

        if any(word in question for word in [
            "recent", "active recently"
        ]):
            return (
                f"{customers.get('recently_active_customers_count', 0)} "
                f"customers had service activity in the last 30 days."
            )

        if any(word in question for word in [
            "total", "registered", "how many", "count"
        ]):
            return (
                f"You currently have "
                f"{customers.get('total_customers', 0)} registered customers, "
                f"including "
                f"{customers.get('active_customers', 0)} active customers."
            )

    # --------------------------------------------------
    # 4. EXISTING JOB QUESTIONS
    # --------------------------------------------------
    if any(word in question for word in [
        "overdue", "late", "delayed"
    ]):
        return (
            f"You currently have "
            f"{insights.get('overdue_jobs_count', 0)} overdue jobs."
        )

    if any(word in question for word in [
        "repair", "being repaired", "in progress"
    ]):
        return (
            f"You currently have "
            f"{insights.get('in_repair_jobs', 0)} jobs in repair."
        )

    if any(word in question for word in [
        "complete", "completed", "delivered"
    ]):
        return (
            f"You have "
            f"{insights.get('completed_jobs', 0)} completed jobs."
        )

    if any(word in question for word in [
        "pending", "waiting"
    ]):
        return (
            f"You currently have "
            f"{insights.get('pending_jobs', 0)} pending jobs."
        )

    if any(word in question for word in [
        "total", "all jobs", "how many jobs"
    ]):
        return (
            f"You have "
            f"{insights.get('total_jobs', 0)} total service jobs."
        )

    if any(word in question for word in [
        "summary", "overview"
    ]):
        return (
            f"Your business summary: "
            f"{insights.get('total_jobs', 0)} total jobs, "
            f"{insights.get('pending_jobs', 0)} pending, "
            f"{insights.get('in_repair_jobs', 0)} in repair, "
            f"{insights.get('completed_jobs', 0)} completed, "
            f"and {insights.get('overdue_jobs_count', 0)} overdue."
        )

    return (
        "I can help you understand customers, repeat customers, "
        "overdue customer jobs, pending jobs, repair progress "
        "and your overall business summary."
    )



def generate_telugu_fallback_answer(question, insights, customer_insights=None):
    """Provide a small Telugu fallback when the local model is unavailable."""
    q = str(question or "").lower()
    inventory = insights.get("inventory_insights", {})
    customers = customer_insights or {}

    if any(word in q for word in ["stock", "inventory", "స్టాక్", "ఇన్వెంటరీ", "స్పేర్"]):
        if any(word in q for word in ["low", "తక్కువ", "కరువు"]):
            return f"ప్రస్తుతం {inventory.get('low_stock_items_count', 0)} వస్తువులు తక్కువ స్టాక్‌లో ఉన్నాయి. వాటిని పరిశీలించి అవసరమైతే తిరిగి నిల్వ చేయండి."
        if any(word in q for word in ["out of stock", "లేవు", "ఖాళీ"]):
            return f"ప్రస్తుతం {inventory.get('out_of_stock_items_count', 0)} వస్తువులు స్టాక్‌లో లేవు. కొనసాగుతున్న రిపేర్ పనులపై వాటి ప్రభావాన్ని పరిశీలించండి."
        return (
            f"మీ వద్ద {inventory.get('total_items', 0)} యాక్టివ్ ఇన్వెంటరీ వస్తువులు, "
            f"{inventory.get('total_units_in_stock', 0)} యూనిట్లు ఉన్నాయి. "
            f"తక్కువ స్టాక్ వస్తువులు {inventory.get('low_stock_items_count', 0)}, "
            f"స్టాక్ లేని వస్తువులు {inventory.get('out_of_stock_items_count', 0)}."
        )

    if any(word in q for word in ["customer", "కస్టమర్", "వినియోగదార"]):
        if any(word in q for word in ["repeat", "మళ్లీ", "తిరిగి"]):
            return f"ఒకటి కంటే ఎక్కువ సర్వీస్ జాబ్స్ ఉన్న కస్టమర్లు {customers.get('repeat_customers_count', 0)} మంది."
        return (
            f"మీ వద్ద మొత్తం {customers.get('total_customers', 0)} మంది నమోదైన కస్టమర్లు ఉన్నారు. "
            f"వారిలో {customers.get('active_customers', 0)} మంది యాక్టివ్ కస్టమర్లు."
        )

    if any(word in q for word in ["overdue", "late", "delayed", "ఆలస్యం", "పెండింగ్"]):
        return f"ప్రస్తుతం {insights.get('overdue_jobs_count', 0)} జాబ్స్ గడువు దాటాయి మరియు {insights.get('pending_jobs', 0)} జాబ్స్ పెండింగ్‌లో ఉన్నాయి. వాటి స్థితిని పరిశీలించండి."

    if any(word in q for word in ["repair", "రిపేర్", "మరమ్మతు"]):
        return f"ప్రస్తుతం {insights.get('in_repair_jobs', 0)} జాబ్స్ రిపేర్‌లో ఉన్నాయి."

    if any(word in q for word in ["complete", "completed", "డెలివరీ", "పూర్తి"]):
        return f"పూర్తయిన సర్వీస్ జాబ్స్ సంఖ్య {insights.get('completed_jobs', 0)}."

    return (
        f"మీ వ్యాపారంలో మొత్తం {insights.get('total_jobs', 0)} సర్వీస్ జాబ్స్ ఉన్నాయి. "
        f"పెండింగ్ {insights.get('pending_jobs', 0)}, రిపేర్‌లో {insights.get('in_repair_jobs', 0)}, "
        f"పూర్తయినవి {insights.get('completed_jobs', 0)}, గడువు దాటినవి {insights.get('overdue_jobs_count', 0)}. "
        "మరింత వివరంగా తెలుసుకోవడానికి జాబ్స్, కస్టమర్లు లేదా ఇన్వెంటరీ గురించి అడగండి."
    )



@business_assistant_bp.post("/ask")
@business_required(allowed_roles=["owner", "manager"])
def ask_business_assistant():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"success": False, "message": "Valid JSON body required"}), 400

    question = data.get("question")
    if not isinstance(question, str) or not question.strip():
        return jsonify({"success": False, "message": "Please enter your question"}), 400

    question = question.strip()
    if len(question) > 500:
        return jsonify({"success": False, "message": "Question must be under 500 characters"}), 400

    requested_language = str(data.get("language", "en") or "en").strip().lower()
    if requested_language in ("telugu", "te"):
        language = "te"
    elif requested_language in ("english", "en"):
        language = "en"
    else:
        return jsonify({"success": False, "message": "Language must be 'en' or 'te'"}), 400

    try:
        # Always fetch fresh data for the authenticated business.
        business_id = g.current_business.id
        
        conversation_history = sanitize_conversation_history(
            data.get("conversation_history", [])
        )
        job_insights = get_business_job_insights(business_id)

        customer_insights = get_business_customer_insights(business_id)

        inventory_insights = get_business_inventory_insights(business_id)

        insights = {
            **job_insights,
            "customer_insights": customer_insights,
            "inventory_insights": inventory_insights,
        }

        ai_answer = generate_business_answer(
            question,
            insights,
            conversation_history=conversation_history,
            language=language,
        )

        if ai_answer:
            answer, provider = ai_answer, "ollama"
        else:
            if language == "te":
                answer = generate_telugu_fallback_answer(question, insights, customer_insights)
            else:
                answer = generate_fallback_answer(question, insights, customer_insights)
            provider = "rule_based_fallback"

        return jsonify({
            "success": True,
            "question": question,
            "answer": answer,
            "provider": provider,
            "language": language,
            "result": {"type": "business_insights", "data": insights},
        }), 200

    except Exception:
        current_app.logger.exception("Business assistant request failed")
        return jsonify({
            "success": False,
            "message": "Unable to process your question right now",
        }), 500
