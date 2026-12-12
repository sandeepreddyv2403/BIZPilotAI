
from datetime import datetime, timezone

from sqlalchemy import or_

from app.extensions import db
from app.models.service_job import ServiceJob


PENDING_STATUSES = [
    "received",
    "confirmed",
    "waiting_for_parts",
]

IN_REPAIR_STATUSES = [
    "in_repair",
    "repair_in_progress",
]

COMPLETED_STATUSES = [
    "ready_for_delivery",
    "delivered",
]

TERMINAL_STATUSES = [
    "delivered",
    "cancelled",
]


def get_business_job_insights(business_id):
    now = datetime.now(timezone.utc)

    base_query = ServiceJob.query.filter(
        ServiceJob.business_id == business_id
    )

    total = base_query.count()

    pending = base_query.filter(
        ServiceJob.status.in_(PENDING_STATUSES)
    ).count()

    in_repair = base_query.filter(
        ServiceJob.status.in_(IN_REPAIR_STATUSES)
    ).count()

    completed = base_query.filter(
        or_(
            ServiceJob.completed_at.isnot(None),
            ServiceJob.delivered_at.isnot(None),
            ServiceJob.status.in_(COMPLETED_STATUSES),
        )
    ).count()

    overdue_query = base_query.filter(
        ServiceJob.expected_delivery_at.isnot(None),
        ServiceJob.expected_delivery_at < now,
        ~ServiceJob.status.in_(TERMINAL_STATUSES),
    )

    overdue_count = overdue_query.count()

    overdue_jobs = (
        overdue_query
        .order_by(ServiceJob.expected_delivery_at.asc())
        .limit(10)
        .all()
    )

    overdue_details = []

    for job in overdue_jobs:
        overdue_details.append({
            "job_id": str(job.id),
            "job_number": job.job_number,
            "customer_name": (
                job.customer.customer_name
                if job.customer else "Unknown"
            ),
            "device_type": job.device_type,
            "status": job.status,
            "expected_delivery_at": (
                job.expected_delivery_at.isoformat()
                if job.expected_delivery_at else None
            ),
        })

    return {
        "total_jobs": total,
        "pending_jobs": pending,
        "in_repair_jobs": in_repair,
        "completed_jobs": completed,
        "overdue_jobs_count": overdue_count,
        "overdue_jobs": overdue_details,
        "generated_at": now.isoformat(),
    }
