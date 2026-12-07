
import math

from decimal import Decimal, InvalidOperation
from uuid import UUID

from app.extensions import db
from app.models import (
    ServiceJob,
    ServiceJobVisitHistory,
    ServiceJobStatusHistory,
    BusinessMember,
)
from datetime import datetime, timezone

from app.models import TechnicianLiveLocation

VISIT_TRANSITIONS = {
    "scheduled": {"en_route"},
    "en_route": {"arrived"},
    "arrived": {"work_started"},
    "work_started": {"work_completed"},
    "work_completed": set(),
}

DEFAULT_GEOFENCE_RADIUS_M = 150
MAX_ACCEPTED_GPS_ACCURACY_M = 50


def _optional_coordinate(data, key, minimum, maximum):
    value = data.get(key)

    if value in (None, ""):
        return None

    try:
        number = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError(f"Invalid {key}")

    if (
        not number.is_finite()
        or number < Decimal(str(minimum))
        or number > Decimal(str(maximum))
    ):
        raise ValueError(f"{key} is outside the permitted range")

    return number


def _optional_accuracy(data):
    value = data.get("location_accuracy_m")

    if value in (None, ""):
        return None

    try:
        accuracy = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError("Invalid location_accuracy_m")

    if (
        not accuracy.is_finite()
        or accuracy < 0
        or accuracy > 10000
    ):
        raise ValueError(
            "location_accuracy_m must be between 0 and 10000"
        )

    return accuracy


def _get_geofence_radius(business):
    configuration = business.service_configuration or {}

    if not isinstance(configuration, dict):
        configuration = {}

    value = configuration.get(
        "geofence_radius_m",
        DEFAULT_GEOFENCE_RADIUS_M,
    )

    try:
        radius = int(value)
    except (TypeError, ValueError):
        radius = DEFAULT_GEOFENCE_RADIUS_M

    return max(25, min(radius, 2000))


def _calculate_distance_m(
    technician_latitude,
    technician_longitude,
    customer_latitude,
    customer_longitude,
):
    earth_radius_m = 6371000

    lat1 = math.radians(float(technician_latitude))
    lon1 = math.radians(float(technician_longitude))
    lat2 = math.radians(float(customer_latitude))
    lon2 = math.radians(float(customer_longitude))

    delta_lat = lat2 - lat1
    delta_lon = lon2 - lon1

    haversine = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(delta_lon / 2) ** 2
    )

    central_angle = 2 * math.atan2(
        math.sqrt(haversine),
        math.sqrt(max(0, 1 - haversine)),
    )

    return round(earth_radius_m * central_angle, 2)


def _verify_geofence(
    job,
    latitude,
    longitude,
    accuracy,
    radius,
    new_status,
):
    # En Route is not an arrival verification event.
    if new_status == "en_route":
        return None, "not_checked"

    # No customer destination coordinates are available.
    if (
        job.service_latitude is None
        or job.service_longitude is None
    ):
        return None, "unverified"

    # A GPS reading without reported accuracy is not reliable
    # enough to confirm geofence arrival.
    if accuracy is None:
        return None, "unverified"

    if accuracy > MAX_ACCEPTED_GPS_ACCURACY_M:
        return None, "unverified"

    distance = _calculate_distance_m(
        latitude,
        longitude,
        job.service_latitude,
        job.service_longitude,
    )

    if distance <= radius:
        return distance, "inside"

    return distance, "outside"


def update_visit_status(business, technician, job_id, data):
    if not isinstance(data, dict):
        raise ValueError("Request body must be a JSON object")

    try:
        job_uuid = UUID(str(job_id))
    except (ValueError, TypeError, AttributeError):
        raise ValueError("Invalid service job ID")

    new_status = data.get("visit_status")

    if new_status not in VISIT_TRANSITIONS:
        raise ValueError("Invalid visit status")

    notes = data.get("notes")

    if notes is not None:
        if not isinstance(notes, str):
            raise ValueError("Notes must be text")

        notes = notes.strip()

        if len(notes) > 2000:
            raise ValueError("Notes cannot exceed 2000 characters")

    latitude = _optional_coordinate(
        data, "technician_latitude", -90, 90
    )

    longitude = _optional_coordinate(
        data, "technician_longitude", -180, 180
    )

    accuracy = _optional_accuracy(data)

    if latitude is None or longitude is None:
        raise ValueError(
            "Technician GPS coordinates are required"
        )

    if (latitude is None) != (longitude is None):
        raise ValueError(
            "Both technician_latitude and technician_longitude are required"
        )

    membership = BusinessMember.query.filter_by(
        business_id=business.id,
        user_id=technician.id,
        role="technician",
        is_active=True,
    ).first()

    if not membership:
        raise PermissionError(
            "Active technician membership required"
        )


    job = (
        ServiceJob.query
        .filter_by(
            id=job_uuid,
            business_id=business.id,
            assigned_technician_id=technician.id,
        )
        .with_for_update(of=ServiceJob)
        .first()
    )


    if not job:
        raise LookupError("Assigned service job not found")

    if job.service_mode != "on_site":
        raise ValueError(
            "Visit status updates are only available for on-site jobs"
        )

    if job.status in {"delivered", "cancelled"}:
        raise ValueError("This service job is already closed")

    current_status = job.visit_status or "not_scheduled"

    if current_status == "not_scheduled":
        raise ValueError(
            "This job does not have a scheduled visit"
        )

    allowed_next = VISIT_TRANSITIONS.get(current_status)

    if allowed_next is None or new_status not in allowed_next:
        raise ValueError(
            f"Cannot change visit status from "
            f"{current_status} to {new_status}"
        )

    geofence_radius = _get_geofence_radius(business)

    distance, geofence_status = _verify_geofence(
        job=job,
        latitude=latitude,
        longitude=longitude,
        accuracy=accuracy,
        radius=geofence_radius,
        new_status=new_status,
    )

    history = ServiceJobVisitHistory(
        business_id=business.id,
        service_job_id=job.id,
        technician_id=technician.id,
        previous_status=current_status,
        new_status=new_status,
        notes=notes,
        technician_latitude=latitude,
        technician_longitude=longitude,
        technician_location_accuracy_m=accuracy,
        distance_from_customer_m=distance,
        geofence_status=geofence_status,
        geofence_radius_m=geofence_radius,
    )

    job.visit_status = new_status

        # Start tracking when the technician begins travelling.
    if new_status == "en_route":
        live_location = TechnicianLiveLocation.query.filter_by(
            business_id=business.id,
            service_job_id=job.id,
        ).first()

        if not live_location:
            live_location = TechnicianLiveLocation(
                business_id=business.id,
                service_job_id=job.id,
                technician_id=technician.id,
            )
            db.session.add(live_location)

        live_location.latitude = latitude
        live_location.longitude = longitude
        live_location.accuracy_m = accuracy
        live_location.is_tracking = True
        live_location.stopped_at = None
        live_location.last_updated_at = datetime.now(timezone.utc)

    # Stop tracking when the technician arrives.
    # The arrival GPS snapshot is still saved in visit history.
    if new_status in {"arrived", "work_completed"}:
        live_location = TechnicianLiveLocation.query.filter_by(
            business_id=business.id,
            service_job_id=job.id,
        ).first()

        if live_location:
            live_location.is_tracking = False
            live_location.stopped_at = datetime.now(timezone.utc)

    # Keep the general job lifecycle synchronized with the on-site visit,
    # and record automatic changes in the normal job-status audit history.
    previous_job_status = job.status
    next_job_status = None

    if new_status == "work_started" and job.status in {
        "received",
        "diagnosing",
        "waiting_for_parts",
    }:
        next_job_status = "in_repair"

    if new_status == "work_completed":
        if job.status != "in_repair":
            raise ValueError(
                "The job must be in repair before the on-site work can be completed"
            )
        # Technician completion sends the job to quality check. Only an
        # owner/manager can approve it for delivery.
        next_job_status = "quality_check"

    if next_job_status and next_job_status != previous_job_status:
        job.status = next_job_status
        db.session.add(ServiceJobStatusHistory(
            business_id=business.id,
            service_job_id=job.id,
            old_status=previous_job_status,
            new_status=next_job_status,
            notes=(
                "Automatically updated when technician started on-site work"
                if new_status == "work_started"
                else "Technician completed on-site work; awaiting quality check"
            ),
            changed_by=technician.id,
        ))

    db.session.add(history)
    db.session.commit()

    return {
        "job_id": str(job.id),
        "job_number": job.job_number,
        "visit_status": job.visit_status,
        "job_status": job.status,
        "technician_latitude": str(latitude),
        "technician_longitude": str(longitude),
        "technician_location_accuracy_m": (
            str(accuracy) if accuracy is not None else None
        ),
        "distance_from_customer_m": (
            str(distance) if distance is not None else None
        ),
        "geofence_status": geofence_status,
        "geofence_radius_m": geofence_radius,
        "updated_at": (
            history.created_at.isoformat()
            if history.created_at
            else None
        ),
    }


def get_visit_history(business, job_id, current_user, role):
    try:
        job_uuid = UUID(str(job_id))
    except (ValueError, TypeError, AttributeError):
        raise ValueError("Invalid service job ID")

    query = ServiceJob.query.filter_by(
        id=job_uuid,
        business_id=business.id,
        service_mode="on_site",
    )

    if role == "technician":
        query = query.filter_by(
            assigned_technician_id=current_user.id
        )
    elif role not in {"owner", "manager"}:
        raise PermissionError("Invalid business role")

    job = query.first()

    if not job:
        raise LookupError("On-site service job not found")

    records = (
        ServiceJobVisitHistory.query
        .filter_by(
            business_id=business.id,
            service_job_id=job.id,
        )
        .order_by(
            ServiceJobVisitHistory.created_at.asc()
        )
        .all()
    )

    return [
        {
            "id": str(record.id),
            "previous_status": record.previous_status,
            "new_status": record.new_status,
            "notes": record.notes,
            "technician_id": str(record.technician_id),
            "technician_latitude": (
                str(record.technician_latitude)
                if record.technician_latitude is not None
                else None
            ),
            "technician_longitude": (
                str(record.technician_longitude)
                if record.technician_longitude is not None
                else None
            ),
            "technician_location_accuracy_m": (
                str(record.technician_location_accuracy_m)
                if record.technician_location_accuracy_m is not None
                else None
            ),
            "distance_from_customer_m": (
                str(record.distance_from_customer_m)
                if record.distance_from_customer_m is not None
                else None
            ),
            "geofence_status": record.geofence_status,
            "geofence_radius_m": record.geofence_radius_m,
            "created_at": (
                record.created_at.isoformat()
                if record.created_at
                else None
            ),
        }
        for record in records
    ]


def _validate_live_location_data(data):
    if not isinstance(data, dict):
        raise ValueError("Request body must be a JSON object")

    latitude = _optional_coordinate(data, "latitude", -90, 90)
    longitude = _optional_coordinate(data, "longitude", -180, 180)
    accuracy = _optional_accuracy({
        "location_accuracy_m": data.get("accuracy_m")
    })

    if latitude is None or longitude is None:
        raise ValueError("Latitude and longitude are required")

    heading = data.get("heading")
    speed = data.get("speed_mps")

    if heading not in (None, ""):
        try:
            heading = Decimal(str(heading))
        except (InvalidOperation, TypeError, ValueError):
            raise ValueError("Invalid heading")

        if not heading.is_finite() or heading < 0 or heading > 360:
            raise ValueError("Heading must be between 0 and 360")

    if speed not in (None, ""):
        try:
            speed = Decimal(str(speed))
        except (InvalidOperation, TypeError, ValueError):
            raise ValueError("Invalid speed_mps")

        if not speed.is_finite() or speed < 0 or speed > 150:
            raise ValueError("Invalid speed_mps")

    return latitude, longitude, accuracy, heading, speed


def update_technician_live_location(
    business,
    technician,
    job_id,
    data,
):
    try:
        job_uuid = UUID(str(job_id))
    except (ValueError, TypeError, AttributeError):
        raise ValueError("Invalid service job ID")

    latitude, longitude, accuracy, heading, speed = (
        _validate_live_location_data(data)
    )

    membership = BusinessMember.query.filter_by(
        business_id=business.id,
        user_id=technician.id,
        role="technician",
        is_active=True,
    ).first()

    if not membership:
        raise PermissionError("Active technician membership required")

    job = ServiceJob.query.filter_by(
        id=job_uuid,
        business_id=business.id,
        assigned_technician_id=technician.id,
    ).first()

    if not job:
        raise LookupError("Assigned service job not found")

    if job.service_mode != "on_site":
        raise ValueError("Live tracking is only available for on-site jobs")

    if job.status in {"delivered", "cancelled"}:
        raise ValueError("This service job is already closed")

    # Only accept live GPS updates while the technician is travelling.
    if job.visit_status != "en_route":
        raise ValueError(
            "Live location updates are only accepted while the visit is en route"
        )

    location = TechnicianLiveLocation.query.filter_by(
        business_id=business.id,
        service_job_id=job.id,
        technician_id=technician.id,
    ).first()

    if not location:
        location = TechnicianLiveLocation(
            business_id=business.id,
            service_job_id=job.id,
            technician_id=technician.id,
        )
        db.session.add(location)

    location.latitude = latitude
    location.longitude = longitude
    location.accuracy_m = accuracy
    location.heading = heading
    location.speed_mps = speed
    location.is_tracking = True
    location.stopped_at = None
    location.last_updated_at = datetime.now(timezone.utc)

    db.session.commit()

    return {
        "job_id": str(job.id),
        "technician_id": str(technician.id),
        "latitude": str(location.latitude),
        "longitude": str(location.longitude),
        "accuracy_m": (
            str(location.accuracy_m)
            if location.accuracy_m is not None else None
        ),
        "heading": (
            str(location.heading) if location.heading is not None else None
        ),
        "speed_mps": (
            str(location.speed_mps) if location.speed_mps is not None else None
        ),
        "is_tracking": location.is_tracking,
        "last_updated_at": location.last_updated_at.isoformat(),
    }


def get_technician_live_location(
    business,
    job_id,
    current_user,
    role,
):
    try:
        job_uuid = UUID(str(job_id))
    except (ValueError, TypeError, AttributeError):
        raise ValueError("Invalid service job ID")

    query = ServiceJob.query.filter_by(
        id=job_uuid,
        business_id=business.id,
        service_mode="on_site",
    )

    if role == "technician":
        query = query.filter_by(
            assigned_technician_id=current_user.id
        )
    elif role not in {"owner", "manager"}:
        raise PermissionError("Invalid business role")

    job = query.first()

    if not job:
        raise LookupError("On-site service job not found")

    location = TechnicianLiveLocation.query.filter_by(
        business_id=business.id,
        service_job_id=job.id,
    ).first()

    if not location:
        return {
            "job_id": str(job.id),
            "job_number": job.job_number,
            "has_location": False,
            "is_tracking": False,
            "location": None,
        }

    return {
        "job_id": str(job.id),
        "job_number": job.job_number,
        "has_location": True,
        "is_tracking": location.is_tracking,
        "location": {
            "technician_id": str(location.technician_id),
            "latitude": str(location.latitude),
            "longitude": str(location.longitude),
            "accuracy_m": (
                str(location.accuracy_m)
                if location.accuracy_m is not None else None
            ),
            "heading": (
                str(location.heading)
                if location.heading is not None else None
            ),
            "speed_mps": (
                str(location.speed_mps)
                if location.speed_mps is not None else None
            ),
            "last_updated_at": location.last_updated_at.isoformat(),
            "started_at": location.started_at.isoformat(),
            "stopped_at": (
                location.stopped_at.isoformat()
                if location.stopped_at else None
            ),
        },
    }