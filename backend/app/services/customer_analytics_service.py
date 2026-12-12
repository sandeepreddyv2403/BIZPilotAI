from datetime import datetime, timedelta, timezone
from sqlalchemy import func
from app.extensions import db
from app.models import Customer, ServiceJob

def _as_utc_start(value):
    return datetime.strptime(value, "%Y-%m-%d").replace(tzinfo=timezone.utc)

def get_customer_analytics(business_id, start_date, end_date):
    """Business-scoped customer analytics. Job counts are based on ServiceJob.created_at."""
    start = _as_utc_start(start_date)
    end_exclusive = _as_utc_start(end_date) + timedelta(days=1)
    all_jobs = (
        db.session.query(
            ServiceJob.customer_id.label("customer_id"),
            func.count(ServiceJob.id).label("lifetime_jobs"),
            func.max(ServiceJob.created_at).label("last_service_at"),
        )
        .filter(ServiceJob.business_id == business_id)
        .group_by(ServiceJob.customer_id)
        .subquery()
    )
    period_jobs = (
        db.session.query(
            ServiceJob.customer_id.label("customer_id"),
            func.count(ServiceJob.id).label("period_jobs"),
        )
        .filter(
            ServiceJob.business_id == business_id,
            ServiceJob.created_at >= start,
            ServiceJob.created_at < end_exclusive,
        )
        .group_by(ServiceJob.customer_id)
        .subquery()
    )
    rows = (
        db.session.query(
            Customer.id,
            Customer.customer_name,
            Customer.created_at,
            Customer.is_active,
            func.coalesce(all_jobs.c.lifetime_jobs, 0).label("lifetime_jobs"),
            all_jobs.c.last_service_at,
            func.coalesce(period_jobs.c.period_jobs, 0).label("period_jobs"),
        )
        .outerjoin(all_jobs, all_jobs.c.customer_id == Customer.id)
        .outerjoin(period_jobs, period_jobs.c.customer_id == Customer.id)
        .filter(Customer.business_id == business_id)
        .all()
    )

    total = len(rows)
    active = sum(1 for r in rows if r.is_active)
    new_customers = sum(1 for r in rows if r.created_at and start <= r.created_at < end_exclusive)
    with_jobs = [r for r in rows if r.lifetime_jobs > 0]
    repeat = [r for r in rows if r.lifetime_jobs > 1]
    period_customers = [r for r in rows if r.period_jobs > 0]
    repeat_period = [r for r in period_customers if r.lifetime_jobs > 1]
    now = datetime.now(timezone.utc)
    inactive_90 = [
        r for r in with_jobs
        if r.last_service_at and r.last_service_at < now - timedelta(days=90)
    ]
    top_repeat = sorted(repeat, key=lambda r: (r.lifetime_jobs, r.last_service_at or datetime.min.replace(tzinfo=timezone.utc)), reverse=True)[:10]

    def iso(value):
        return value.isoformat() if value else None

    denominator = len(period_customers)
    return {
        "period": {"start_date": start_date, "end_date": end_date},
        "summary": {
            "total_customers": total,
            "active_customers": active,
            "inactive_customers": total - active,
            "new_customers": new_customers,
            "customers_with_jobs": len(with_jobs),
            "customers_in_period": denominator,
            "repeat_customers_lifetime": len(repeat),
            "repeat_customers_in_period": len(repeat_period),
            "repeat_rate_percent": round((len(repeat_period) / denominator) * 100, 1) if denominator else 0,
            "inactive_90_days": len(inactive_90),
        },
        "top_repeat_customers": [
            {
                "customer_name": r.customer_name,
                "total_jobs": int(r.lifetime_jobs or 0),
                "last_service_at": iso(r.last_service_at),
            } for r in top_repeat
        ],
        "generated_at": now.isoformat(),
        "definitions": {
            "new_customers": "Customers created during the selected period.",
            "repeat_customers": "Customers with more than one service job across their lifetime.",
            "repeat_rate": "Customers with more than one lifetime job divided by customers with at least one job created in the selected period.",
            "inactive_90_days": "Customers with at least one service job whose last job creation date is more than 90 days ago.",
        },
    }
