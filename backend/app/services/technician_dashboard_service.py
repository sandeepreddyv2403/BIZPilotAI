
from datetime import datetime, date, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.models import ServiceJob
from app.services.service_job_service import serialize_job


ACTIVE_STATUSES = {
    "received",
    "diagnosing",
    "waiting_for_parts",
    "in_repair",
    "quality_check",
}

COMPLETED_STATUSES = {
    "ready_for_delivery",
    "delivered",
}


def get_business_timezone(business):
    timezone_name = business.timezone or "Asia/Kolkata"

    try:
        return ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("Asia/Kolkata")


def get_technician_dashboard(business, user):
    """
    Dashboard data for the authenticated technician.

    All job queries are restricted to the current business
    and the currently authenticated technician.
    """

    base_query = ServiceJob.query.filter_by(
        business_id=business.id,
        assigned_technician_id=user.id,
    )

    total_jobs = base_query.count()

    pending_jobs = base_query.filter(
        ServiceJob.status.in_({
            "received",
            "diagnosing",
            "waiting_for_parts",
        })
    ).count()

    in_progress_jobs = base_query.filter(
        ServiceJob.status.in_({
            "in_repair",
            "quality_check",
        })
    ).count()

    completed_jobs = base_query.filter(
        ServiceJob.status.in_(COMPLETED_STATUSES)
    ).count()

    cancelled_jobs = base_query.filter_by(
        status="cancelled"
    ).count()

    # Calculate today's boundaries using the business timezone.
    local_tz = get_business_timezone(business)
    today = datetime.now(local_tz).date()

    local_start = datetime.combine(
        today,
        time.min,
        tzinfo=local_tz,
    )

    local_end = local_start + timedelta(days=1)

    start_utc = local_start.astimezone(timezone.utc)
    end_utc = local_end.astimezone(timezone.utc)

    today_visits = (
        base_query
        .filter(
            ServiceJob.service_mode == "on_site",
            ServiceJob.scheduled_visit_at >= start_utc,
            ServiceJob.scheduled_visit_at < end_utc,
            ServiceJob.status.notin_({
                "delivered",
                "cancelled",
            }),
        )
        .order_by(ServiceJob.scheduled_visit_at.asc())
        .all()
    )

    # Upcoming visits: after today, within the next seven days.
    upcoming_end = end_utc + timedelta(days=7)

    upcoming_visits = (
        base_query
        .filter(
            ServiceJob.service_mode == "on_site",
            ServiceJob.scheduled_visit_at >= end_utc,
            ServiceJob.scheduled_visit_at < upcoming_end,
            ServiceJob.status.notin_({
                "delivered",
                "cancelled",
            }),
        )
        .order_by(ServiceJob.scheduled_visit_at.asc())
        .limit(20)
        .all()
    )

    recent_jobs = (
        base_query
        .order_by(ServiceJob.updated_at.desc())
        .limit(10)
        .all()
    )

    return {
        "summary": {
            "total_jobs": total_jobs,
            "pending_jobs": pending_jobs,
            "in_progress_jobs": in_progress_jobs,
            "completed_jobs": completed_jobs,
            "cancelled_jobs": cancelled_jobs,
            "today_visits": len(today_visits),
        },
        "today_visits": [
            serialize_job(job)
            for job in today_visits
        ],
        "upcoming_visits": [
            serialize_job(job)
            for job in upcoming_visits
        ],
        "recent_jobs": [
            serialize_job(job)
            for job in recent_jobs
        ],
        "business_date": today.isoformat(),
        "timezone": str(local_tz),
    }
