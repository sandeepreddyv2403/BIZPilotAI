from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from flask import Blueprint, jsonify, request, g, current_app
from sqlalchemy import func

from app.extensions import db
from app.middleware.auth_required import business_required
from app.models import (
    Customer,
    ServiceJob,
    TechnicianExpenseSubmission,
)
from app.services.inventory_dashboard_service import get_inventory_dashboard

business_analytics_bp = Blueprint("business_analytics", __name__)


def _parse_date(value, fallback):
    if not value:
        return fallback
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValueError("Dates must use YYYY-MM-DD format")


def _money(value):
    return str(Decimal(str(value or 0)).quantize(Decimal("0.01")))


@business_analytics_bp.route("/dashboard", methods=["GET"])
@business_required(allowed_roles=["owner", "manager"])
def dashboard_analytics():
    try:
        today = datetime.now(timezone.utc).date()
        start_date = _parse_date(request.args.get("start_date"), today - timedelta(days=29))
        end_date = _parse_date(request.args.get("end_date"), today)
        if start_date > end_date:
            return jsonify({"success": False, "message": "Start date cannot be after end date"}), 400
        if (end_date - start_date).days > 365:
            return jsonify({"success": False, "message": "Date range cannot exceed 366 days"}), 400

        start_at = datetime.combine(start_date, time.min, tzinfo=timezone.utc)
        end_exclusive = datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=timezone.utc)
        business_id = g.current_business.id

        jobs = ServiceJob.query.filter(
            ServiceJob.business_id == business_id,
            ServiceJob.created_at >= start_at,
            ServiceJob.created_at < end_exclusive,
        )
        total_jobs = jobs.count()
        completed_statuses = ["ready_for_delivery", "delivered"]
        terminal_statuses = completed_statuses + ["cancelled"]
        completed_jobs = jobs.filter(ServiceJob.status.in_(completed_statuses)).count()
        active_jobs = jobs.filter(~ServiceJob.status.in_(terminal_statuses)).count()
        cancelled_jobs = jobs.filter(ServiceJob.status == "cancelled").count()

        customers_total = Customer.query.filter_by(business_id=business_id, is_active=True).count()
        new_customers = Customer.query.filter(
            Customer.business_id == business_id,
            Customer.is_active.is_(True),
            Customer.created_at >= start_at,
            Customer.created_at < end_exclusive,
        ).count()

        completed_value = db.session.query(func.coalesce(func.sum(ServiceJob.final_cost), 0)).filter(
            ServiceJob.business_id == business_id,
            ServiceJob.created_at >= start_at,
            ServiceJob.created_at < end_exclusive,
            ServiceJob.status.in_(completed_statuses),
        ).scalar()

        approved_expense_total = db.session.query(func.coalesce(func.sum(TechnicianExpenseSubmission.total_cost), 0)).filter(
            TechnicianExpenseSubmission.business_id == business_id,
            TechnicianExpenseSubmission.status == "approved",
            TechnicianExpenseSubmission.reviewed_at >= start_at,
            TechnicianExpenseSubmission.reviewed_at < end_exclusive,
        ).scalar()
        pending_expenses = TechnicianExpenseSubmission.query.filter_by(
            business_id=business_id, status="pending"
        ).count()
        pending_expense_amount = db.session.query(func.coalesce(func.sum(TechnicianExpenseSubmission.total_cost), 0)).filter(
            TechnicianExpenseSubmission.business_id == business_id,
            TechnicianExpenseSubmission.status == "pending",
        ).scalar()

        inventory = get_inventory_dashboard(g.current_business)
        inventory_summary = inventory.get("summary", {})

        # Daily job volume is grouped in Python for consistent date serialization.
        job_rows = jobs.with_entities(ServiceJob.created_at, ServiceJob.status).all()
        daily = {}
        for created_at, status in job_rows:
            if not created_at:
                continue
            day_key = created_at.date().isoformat()
            daily.setdefault(day_key, {"date": day_key, "jobs": 0, "completed": 0})
            daily[day_key]["jobs"] += 1
            if status in completed_statuses:
                daily[day_key]["completed"] += 1
        trend = []
        cursor = start_date
        while cursor <= end_date:
            key = cursor.isoformat()
            trend.append(daily.get(key, {"date": key, "jobs": 0, "completed": 0}))
            cursor += timedelta(days=1)

        return jsonify({
            "success": True,
            "data": {
                "period": {"start_date": start_date.isoformat(), "end_date": end_date.isoformat()},
                "summary": {
                    "total_jobs": total_jobs,
                    "active_jobs": active_jobs,
                    "completed_jobs": completed_jobs,
                    "cancelled_jobs": cancelled_jobs,
                    "total_customers": customers_total,
                    "new_customers": new_customers,
                    "completed_job_value": _money(completed_value),
                    "approved_technician_expenses": _money(approved_expense_total),
                    "pending_expenses": pending_expenses,
                    "pending_expense_amount": _money(pending_expense_amount),
                },
                "inventory": {
                    "total_items": inventory_summary.get("total_items", 0),
                    "low_stock_count": inventory_summary.get("low_stock_count", 0),
                    "out_of_stock_count": inventory_summary.get("out_of_stock_count", 0),
                    "pending_requests": inventory_summary.get("pending_requests", 0),
                    "estimated_inventory_value": inventory_summary.get("inventory_value", "0.00"),
                },
                "job_trend": trend,
                "financial_note": "Completed job value is based on final_cost for completed jobs created in the selected period. It is not confirmed cash collected or recognized revenue. Approved technician expenses are approval totals, not a complete profit calculation.",
            },
        }), 200
    except ValueError as error:
        return jsonify({"success": False, "message": str(error)}), 400
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Business analytics dashboard failed")
        return jsonify({"success": False, "message": "Unable to load business analytics"}), 500
