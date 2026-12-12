
from datetime import datetime, timedelta, timezone

from sqlalchemy import case, func, and_

from app.extensions import db
from app.models import Customer, ServiceJob


TERMINAL_STATUSES = ["delivered", "cancelled"]

ACTIVE_JOB_STATUSES = [
    "received",
    "confirmed",
    "waiting_for_parts",
    "in_repair",
    "repair_in_progress",
]


def get_business_customer_insights(business_id):
    """
    Return customer intelligence for one authenticated business.

    All customer and service-job queries are scoped to business_id.
    No customer phone numbers, email addresses or private notes
    are sent to the AI.
    """

    now = datetime.now(timezone.utc)
    recent_cutoff = now - timedelta(days=30)

    overdue_condition = and_(
        ServiceJob.expected_delivery_at.isnot(None),
        ServiceJob.expected_delivery_at < now,
        ~ServiceJob.status.in_(TERMINAL_STATUSES),
    )

    # Aggregate service-job data once per customer.
    job_stats = (
        db.session.query(
            ServiceJob.customer_id.label("customer_id"),
            func.count(ServiceJob.id).label("total_jobs"),
            func.sum(
                case(
                    (overdue_condition, 1),
                    else_=0,
                )
            ).label("overdue_jobs"),
            func.sum(
                case(
                    (
                        ServiceJob.status.in_(ACTIVE_JOB_STATUSES),
                        1,
                    ),
                    else_=0,
                )
            ).label("active_jobs"),
            func.max(ServiceJob.created_at).label("last_service_at"),
        )
        .filter(ServiceJob.business_id == business_id)
        .group_by(ServiceJob.customer_id)
        .subquery()
    )

    # Only customers belonging to this business are included.
    customer_rows = (
        db.session.query(
            Customer.id,
            Customer.customer_name,
            Customer.created_at,
            Customer.is_active,
            func.coalesce(job_stats.c.total_jobs, 0).label("total_jobs"),
            func.coalesce(job_stats.c.overdue_jobs, 0).label("overdue_jobs"),
            func.coalesce(job_stats.c.active_jobs, 0).label("active_jobs"),
            job_stats.c.last_service_at,
        )
        .outerjoin(
            job_stats,
            Customer.id == job_stats.c.customer_id,
        )
        .filter(Customer.business_id == business_id)
        .all()
    )

    total_customers = len(customer_rows)

    active_customers = sum(
        1 for customer in customer_rows if customer.is_active
    )

    inactive_customers = total_customers - active_customers

    customers_with_jobs = [
        customer
        for customer in customer_rows
        if customer.total_jobs > 0
    ]

    repeat_customers = [
        customer
        for customer in customers_with_jobs
        if customer.total_jobs > 1
    ]

    customers_with_overdue_jobs = [
        customer
        for customer in customer_rows
        if customer.overdue_jobs > 0
    ]

    recently_active_customers = [
        customer
        for customer in customer_rows
        if customer.last_service_at
        and customer.last_service_at >= recent_cutoff
    ]

    def customer_summary(customer):
        return {
            "customer_name": customer.customer_name,
            "total_jobs": int(customer.total_jobs or 0),
            "active_jobs": int(customer.active_jobs or 0),
            "overdue_jobs": int(customer.overdue_jobs or 0),
            "last_service_at": (
                customer.last_service_at.isoformat()
                if customer.last_service_at
                else None
            ),
        }

    top_repeat_customers = sorted(
        repeat_customers,
        key=lambda customer: customer.total_jobs,
        reverse=True,
    )[:10]

    overdue_customer_details = sorted(
        customers_with_overdue_jobs,
        key=lambda customer: customer.overdue_jobs,
        reverse=True,
    )[:10]

    recent_customer_details = sorted(
        recently_active_customers,
        key=lambda customer: customer.last_service_at,
        reverse=True,
    )[:10]

    return {
        "total_customers": total_customers,
        "active_customers": active_customers,
        "inactive_customers": inactive_customers,
        "customers_with_jobs": len(customers_with_jobs),
        "repeat_customers_count": len(repeat_customers),
        "customers_with_overdue_jobs": len(
            customers_with_overdue_jobs
        ),
        "recently_active_customers_count": len(
            recently_active_customers
        ),
        "repeat_customers": [
            customer_summary(customer)
            for customer in top_repeat_customers
        ],
        "overdue_customers": [
            customer_summary(customer)
            for customer in overdue_customer_details
        ],
        "recent_customers": [
            customer_summary(customer)
            for customer in recent_customer_details
        ],
        "generated_at": now.isoformat(),
    }
