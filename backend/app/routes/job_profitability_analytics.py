from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from flask import Blueprint, current_app, g, jsonify, request
from sqlalchemy import func, case

from app.extensions import db
from app.middleware.auth_required import business_required
from app.models import ServiceJob, ServiceJobCostEntry, Customer, User

job_profitability_bp = Blueprint("job_profitability", __name__)
COMPLETED = ("ready_for_delivery", "delivered")


def _parse_date(value, fallback):
    if not value:
        return fallback
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValueError("Dates must use YYYY-MM-DD format")


def _money(value):
    return str(Decimal(str(value or 0)).quantize(Decimal("0.01")))


@job_profitability_bp.route("/jobs", methods=["GET"])
@business_required(allowed_roles=["owner", "manager"])
def job_profitability():
    try:
        today = datetime.now(timezone.utc).date()
        start_date = _parse_date(request.args.get("start_date"), today - timedelta(days=29))
        end_date = _parse_date(request.args.get("end_date"), today)
        if start_date > end_date:
            return jsonify({"success": False, "message": "Start date cannot be after end date"}), 400
        if (end_date - start_date).days > 365:
            return jsonify({"success": False, "message": "Date range cannot exceed 366 days"}), 400

        start_at = datetime.combine(start_date, time.min, tzinfo=timezone.utc)
        end_at = datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=timezone.utc)
        business_id = g.current_business.id

        costs = db.session.query(
            ServiceJobCostEntry.service_job_id.label("job_id"),
            func.coalesce(func.sum(ServiceJobCostEntry.total_cost), 0).label("total_cost"),
            func.coalesce(func.sum(case((ServiceJobCostEntry.category == "parts", ServiceJobCostEntry.total_cost), else_=0)), 0).label("parts_cost"),
            func.coalesce(func.sum(case((ServiceJobCostEntry.category == "labour", ServiceJobCostEntry.total_cost), else_=0)), 0).label("labour_cost"),
            func.coalesce(func.sum(case((ServiceJobCostEntry.category == "other", ServiceJobCostEntry.total_cost), else_=0)), 0).label("other_cost"),
        ).filter(ServiceJobCostEntry.business_id == business_id).group_by(ServiceJobCostEntry.service_job_id).subquery()

        rows = db.session.query(
            ServiceJob, Customer.customer_name, User.full_name,
            func.coalesce(costs.c.total_cost, 0),
            func.coalesce(costs.c.parts_cost, 0),
            func.coalesce(costs.c.labour_cost, 0),
            func.coalesce(costs.c.other_cost, 0),
        ).outerjoin(Customer, Customer.id == ServiceJob.customer_id)         .outerjoin(User, User.id == ServiceJob.assigned_technician_id)         .outerjoin(costs, costs.c.job_id == ServiceJob.id)         .filter(ServiceJob.business_id == business_id,
                 ServiceJob.created_at >= start_at,
                 ServiceJob.created_at < end_at)         .order_by(ServiceJob.created_at.desc()).all()

        jobs = []
        completed_revenue = Decimal("0.00")
        completed_cost = Decimal("0.00")
        parts_total = Decimal("0.00")
        labour_total = Decimal("0.00")
        other_total = Decimal("0.00")
        for job, customer_name, technician_name, total_cost, parts_cost, labour_cost, other_cost in rows:
            cost = Decimal(str(total_cost or 0))
            parts = Decimal(str(parts_cost or 0))
            labour = Decimal(str(labour_cost or 0))
            other = Decimal(str(other_cost or 0))
            is_completed = job.status in COMPLETED
            revenue = Decimal(str(job.final_cost or 0)) if is_completed else None
            profit = (revenue - cost) if revenue is not None else None
            if is_completed:
                completed_revenue += revenue
                completed_cost += cost
                parts_total += parts
                labour_total += labour
                other_total += other
            jobs.append({
                "id": str(job.id), "job_number": job.job_number,
                "customer_name": customer_name or "Customer",
                "technician_name": technician_name or "Unassigned",
                "job_category": job.job_category, "device_type": job.device_type,
                "status": job.status, "created_at": job.created_at.isoformat() if job.created_at else None,
                "is_completed": is_completed, "revenue": _money(revenue) if revenue is not None else None,
                "parts_cost": _money(parts), "labour_cost": _money(labour),
                "other_cost": _money(other), "total_cost": _money(cost),
                "gross_profit": _money(profit) if profit is not None else None,
                "margin_percent": round(float((profit / revenue) * 100), 2) if revenue and revenue > 0 else None,
            })

        completed = [item for item in jobs if item["is_completed"]]
        profitable = [item for item in completed if Decimal(item["gross_profit"]) > 0]
        loss_making = [item for item in completed if Decimal(item["gross_profit"]) < 0]
        breakeven = [item for item in completed if Decimal(item["gross_profit"]) == 0]
        completed_count = len(completed)
        gross_profit = completed_revenue - completed_cost
        average_profit = gross_profit / completed_count if completed_count else Decimal("0.00")
        average_margin = (gross_profit / completed_revenue * 100) if completed_revenue > 0 else Decimal("0.00")

        return jsonify({"success": True, "data": {
            "period": {"start_date": start_date.isoformat(), "end_date": end_date.isoformat()},
            "summary": {
                "completed_jobs": completed_count,
                "completed_job_revenue": _money(completed_revenue),
                "recorded_job_cost": _money(completed_cost),
                "gross_profit": _money(gross_profit),
                "average_profit_per_job": _money(average_profit),
                "gross_margin_percent": round(float(average_margin), 2),
                "profitable_jobs": len(profitable), "loss_making_jobs": len(loss_making),
                "break_even_jobs": len(breakeven),
            },
            "cost_breakdown": {"parts": _money(parts_total), "labour": _money(labour_total), "other": _money(other_total)},
            "jobs": jobs,
            "financial_note": "Profitability is calculated only for completed jobs using final_cost minus recorded service-job cost entries. It is gross job profit, not net business profit; overheads, taxes, discounts and unrecorded costs are not included. Approved technician expenses are included only when they have been converted into job cost entries.",
        }}), 200
    except ValueError as error:
        return jsonify({"success": False, "message": str(error)}), 400
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Job profitability analytics failed")
        return jsonify({"success": False, "message": "Unable to load job profitability analytics"}), 500
