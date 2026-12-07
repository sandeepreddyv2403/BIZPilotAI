
from datetime import datetime
from uuid import UUID

from app.extensions import db
from app.models import ServiceJob, User, BusinessMember
from app.services.service_job_service import serialize_job
from decimal import Decimal, InvalidOperation

FINAL_STATUSES = {"delivered", "cancelled"}


def validate_visit_coordinates(data, job):
    latitude = data.get("service_latitude", job.service_latitude)
    longitude = data.get("service_longitude", job.service_longitude)

    if latitude in (None, "") and longitude in (None, ""):
        return None, None

    if latitude in (None, "") or longitude in (None, ""):
        raise ValueError("Both service latitude and longitude are required")

    try:
        latitude = Decimal(str(latitude))
        longitude = Decimal(str(longitude))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError("Invalid service location coordinates")

    if not latitude.is_finite() or not longitude.is_finite():
        raise ValueError("Invalid service location coordinates")
    if not Decimal("-90") <= latitude <= Decimal("90"):
        raise ValueError("Service latitude must be between -90 and 90")
    if not Decimal("-180") <= longitude <= Decimal("180"):
        raise ValueError("Service longitude must be between -180 and 180")

    return latitude, longitude

def parse_visit_datetime(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("scheduled_visit_at is required")

    try:
        visit_time = datetime.fromisoformat(
            value.strip().replace("Z", "+00:00")
        )
    except ValueError:
        raise ValueError(
            "Invalid scheduled_visit_at. Use an ISO 8601 datetime."
        )

    if visit_time.tzinfo is None:
        raise ValueError(
            "scheduled_visit_at must include a timezone offset"
        )

    return visit_time


def schedule_on_site_visit(business, job_id, data):
    if not isinstance(data, dict):
        raise ValueError("Request body must be a JSON object")

    try:
        job_uuid = UUID(str(job_id))
    except (ValueError, TypeError, AttributeError):
        raise ValueError("Invalid service job ID")

    job = ServiceJob.query.filter_by(
        id=job_uuid,
        business_id=business.id,
    ).with_for_update().first()

    if not job:
        raise LookupError("Service job not found")

    if job.status in FINAL_STATUSES:
        raise ValueError(
            "A visit cannot be scheduled for a delivered or cancelled job"
        )

    if job.service_mode != "on_site":
        raise ValueError(
            "Visit scheduling is only available for on-site service jobs"
        )

    if not business.supports_on_site:
        raise ValueError(
            "On-site services are disabled for this business"
        )

    scheduled_visit_at = parse_visit_datetime(
        data.get("scheduled_visit_at")
    )

    service_address = data.get(
        "service_address",
        job.service_address,
    )

    if not isinstance(service_address, str) or not service_address.strip():
        raise ValueError("Customer service address is required")

    service_address = service_address.strip()

    if len(service_address) > 2000:
        raise ValueError("Service address is too long")

    job.service_latitude, job.service_longitude = validate_visit_coordinates(
        data,
        job,
    )

    technician_id = data.get("technician_id", None)

    if technician_id is not None:
        try:
            technician_uuid = UUID(str(technician_id))
        except (ValueError, TypeError, AttributeError):
            raise ValueError("Invalid technician ID")

        technician = User.query.filter_by(
            id=technician_uuid,
            is_active=True,
        ).first()

        if not technician:
            raise LookupError("Active technician not found")

        membership = BusinessMember.query.filter_by(
            business_id=business.id,
            user_id=technician_uuid,
            role="technician",
            is_active=True,
        ).first()

        if not membership:
            raise ValueError(
                "Technician does not belong to this business "
                "or is inactive"
            )

        job.assigned_technician_id = technician_uuid

    elif "technician_id" in data:
        # Explicit null means unassign the current technician.
        job.assigned_technician_id = None

    job.service_address = service_address
    job.scheduled_visit_at = scheduled_visit_at
    job.visit_status = "scheduled"

    db.session.commit()

    return serialize_job(job)
