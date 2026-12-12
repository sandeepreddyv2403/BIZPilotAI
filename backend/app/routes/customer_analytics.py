from datetime import datetime, timedelta, timezone
from flask import Blueprint, jsonify, request, g
from app.middleware.auth_required import business_required
from app.services.customer_analytics_service import get_customer_analytics
import logging

logger = logging.getLogger(__name__)
customer_analytics_bp = Blueprint("customer_analytics", __name__)

@customer_analytics_bp.route("/analytics", methods=["GET"])
@business_required(allowed_roles=["owner", "manager"])
def customer_analytics():
    end_default = datetime.now(timezone.utc).date()
    start_default = end_default - timedelta(days=29)
    start_date = request.args.get("start_date", start_default.isoformat())
    end_date = request.args.get("end_date", end_default.isoformat())
    try:
        start = datetime.strptime(start_date, "%Y-%m-%d").date()
        end = datetime.strptime(end_date, "%Y-%m-%d").date()
    except ValueError:
        return jsonify({"success": False, "message": "Dates must use YYYY-MM-DD format."}), 400
    if start > end:
        return jsonify({"success": False, "message": "start_date must be on or before end_date."}), 400
    if (end - start).days > 366:
        return jsonify({"success": False, "message": "Date range cannot exceed 367 days."}), 400
    try:
        data = get_customer_analytics(g.current_business.id, start.isoformat(), end.isoformat())
        return jsonify({"success": True, "data": data}), 200
    except Exception:
        from app.extensions import db
        db.session.rollback()
        logger.exception("Customer analytics failed")
        return jsonify({"success": False, "message": "Unable to load customer analytics."}), 500
