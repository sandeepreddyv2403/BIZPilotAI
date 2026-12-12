from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from app.extensions import db
from app.models import BusinessMember, ServiceJob, TechnicianExpenseSubmission, User


COMPLETED_STATUSES = {"ready_for_delivery", "delivered"}
ACTIVE_STATUSES = {"diagnosing", "waiting_for_parts", "in_repair", "quality_check"}
PENDING_STATUSES = {"received"}


def _parse_date(value, fallback):
    if not value:
        return fallback
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValueError("Dates must use YYYY-MM-DD format.")


def _money(value):
    return float(value or 0)


def get_technician_performance(business, start_date=None, end_date=None):
    today = datetime.now(timezone.utc).date()
    end_day = _parse_date(end_date, today)
    start_day = _parse_date(start_date, end_day - timedelta(days=29))
    if start_day > end_day:
        raise ValueError("Start date cannot be after end date.")

    start_at = datetime.combine(start_day, time.min, tzinfo=timezone.utc)
    end_at = datetime.combine(end_day + timedelta(days=1), time.min, tzinfo=timezone.utc)

    members = (
        db.session.query(BusinessMember, User)
        .join(User, User.id == BusinessMember.user_id)
        .filter(
            BusinessMember.business_id == business.id,
            BusinessMember.role == "technician",
            BusinessMember.is_active.is_(True),
            User.is_active.is_(True),
        )
        .order_by(User.full_name.asc())
        .all()
    )

    technician_rows = []
    for member, user in members:
        jobs = (
            ServiceJob.query
            .filter(
                ServiceJob.business_id == business.id,
                ServiceJob.assigned_technician_id == user.id,
                ServiceJob.created_at >= start_at,
                ServiceJob.created_at < end_at,
            )
            .all()
        )

        total = len(jobs)
        completed = [job for job in jobs if (job.status or "").lower() in COMPLETED_STATUSES]
        active = [job for job in jobs if (job.status or "").lower() in ACTIVE_STATUSES]
        pending = [job for job in jobs if (job.status or "").lower() in PENDING_STATUSES]
        cancelled = [job for job in jobs if (job.status or "").lower() == "cancelled"]

        durations = []
        for job in completed:
            finished_at = job.completed_at or job.delivered_at
            if job.created_at and finished_at:
                seconds = (finished_at - job.created_at).total_seconds()
                if seconds >= 0:
                    durations.append(seconds / 3600)

        approved_expenses = (
            db.session.query(db.func.coalesce(db.func.sum(TechnicianExpenseSubmission.total_cost), 0))
            .filter(
                TechnicianExpenseSubmission.business_id == business.id,
                TechnicianExpenseSubmission.technician_id == user.id,
                TechnicianExpenseSubmission.status == "approved",
                TechnicianExpenseSubmission.created_at >= start_at,
                TechnicianExpenseSubmission.created_at < end_at,
            )
            .scalar()
        )
        pending_expenses = (
            db.session.query(db.func.coalesce(db.func.sum(TechnicianExpenseSubmission.total_cost), 0))
            .filter(
                TechnicianExpenseSubmission.business_id == business.id,
                TechnicianExpenseSubmission.technician_id == user.id,
                TechnicianExpenseSubmission.status == "pending",
                TechnicianExpenseSubmission.created_at >= start_at,
                TechnicianExpenseSubmission.created_at < end_at,
            )
            .scalar()
        )

        completion_rate = (len(completed) / total * 100) if total else 0
        avg_hours = (sum(durations) / len(durations)) if durations else None
        technician_rows.append({
            "technician_id": str(user.id),
            "technician_name": user.full_name,
            "total_jobs": total,
            "completed_jobs": len(completed),
            "active_jobs": len(active),
            "pending_jobs": len(pending),
            "cancelled_jobs": len(cancelled),
            "completion_rate_percent": round(completion_rate, 1),
            "average_completion_hours": round(avg_hours, 1) if avg_hours is not None else None,
            "approved_expenses": _money(approved_expenses),
            "pending_expenses": _money(pending_expenses),
        })

    technician_rows.sort(key=lambda row: (row["completed_jobs"], row["completion_rate_percent"]), reverse=True)
    totals = {
        "technicians": len(technician_rows),
        "assigned_jobs": sum(row["total_jobs"] for row in technician_rows),
        "completed_jobs": sum(row["completed_jobs"] for row in technician_rows),
        "active_jobs": sum(row["active_jobs"] for row in technician_rows),
        "pending_jobs": sum(row["pending_jobs"] for row in technician_rows),
        "approved_expenses": round(sum(row["approved_expenses"] for row in technician_rows), 2),
        "pending_expenses": round(sum(row["pending_expenses"] for row in technician_rows), 2),
    }
    totals["completion_rate_percent"] = round(
        totals["completed_jobs"] / totals["assigned_jobs"] * 100, 1
    ) if totals["assigned_jobs"] else 0

    return {
        "period": {"start_date": start_day.isoformat(), "end_date": end_day.isoformat()},
        "summary": totals,
        "technicians": technician_rows,
        "notes": {
            "job_period": "Jobs are grouped by their creation date within the selected period.",
            "completion_time": "Average duration uses created_at to completed_at, falling back to delivered_at. Jobs without a completion timestamp are excluded.",
            "expenses": "Approved and pending technician expense submissions are shown separately and are not added to job costs here.",
        },
    }
