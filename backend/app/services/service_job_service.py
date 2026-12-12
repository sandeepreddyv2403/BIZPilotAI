
import secrets
import uuid

from datetime import datetime, timezone, timedelta
from decimal import Decimal, InvalidOperation

from sqlalchemy import or_
from app.services.automation.event_publisher import publish_automation_event
from app.extensions import db
from app.models import (
    ServiceJob,
    ServiceJobStatusHistory,
    Customer,
    User,
    BusinessMember,
    TechnicianLiveLocation,
    ServiceJobSLAPolicy,
)
from app.services.service_job_custom_field_service import (
    save_service_job_custom_fields,
    get_service_job_custom_field_values,
)

JOB_STATUSES = {
    "received",
    "diagnosing",
    "waiting_for_parts",
    "in_repair",
    "quality_check",
    "ready_for_delivery",
    "delivered",
    "cancelled",
}

JOB_PRIORITIES = {"low", "normal", "high", "urgent"}


DEFAULT_SLA_MINUTES = {"low": 4320, "normal": 2880, "high": 1440, "urgent": 240}

def _build_service_job_event_payload(job):
    customer = job.customer
    technician = job.technician

    return {
        "job": {
            "id": str(job.id),
            "job_number": job.job_number,
            "status": job.status,
            "priority": job.priority,
            "visit_status": job.visit_status,
            "device_type": job.device_type,
            "brand": job.brand or "",
            "model": job.model or "",
            "assigned_technician_id": (
                str(job.assigned_technician_id)
                if job.assigned_technician_id
                else None
            ),
        },
        "customer": {
            "id": str(customer.id),
            "name": customer.customer_name,
            "email": customer.email,
            "phone": customer.phone,
        } if customer else {},
        "technician": {
            "id": str(technician.id),
            "name": technician.full_name,
        } if technician else {},
    }

def get_sla_target_minutes(business_id, priority):
    policy = ServiceJobSLAPolicy.query.filter_by(
        business_id=business_id, priority=priority, is_active=True
    ).first()
    return policy.target_minutes if policy else DEFAULT_SLA_MINUTES[priority]


def get_sla_state(job, now=None):
    now = now or datetime.now(timezone.utc)
    due_at = job.sla_due_at
    if not due_at:
        return {"sla_due_at": None, "sla_target_minutes": job.sla_target_minutes,
                "sla_status": "not_configured", "sla_remaining_minutes": None,
                "sla_overdue_minutes": 0}
    if due_at.tzinfo is None:
        due_at = due_at.replace(tzinfo=timezone.utc)
    remaining = int((due_at - now).total_seconds() // 60)
    if job.status in {"delivered", "cancelled"}:
        state = "completed"
    elif remaining < 0:
        state = "overdue"
    else:
        state = "on_track"
    return {
        "sla_due_at": due_at.isoformat(),
        "sla_target_minutes": job.sla_target_minutes,
        "sla_status": state,
        "sla_remaining_minutes": max(0, remaining),
        "sla_overdue_minutes": max(0, -remaining) if state == "overdue" else 0,
    }


def get_business_sla_policies(business):
    rows = {row.priority: row for row in ServiceJobSLAPolicy.query.filter_by(
        business_id=business.id).all()}
    return [{
        "priority": priority,
        "target_minutes": rows[priority].target_minutes if priority in rows and rows[priority].is_active else DEFAULT_SLA_MINUTES[priority],
        "target_hours": round((rows[priority].target_minutes if priority in rows and rows[priority].is_active else DEFAULT_SLA_MINUTES[priority]) / 60, 2),
        "is_default": not (priority in rows and rows[priority].is_active),
    } for priority in ("low", "normal", "high", "urgent")]


def update_business_sla_policies(business, policies):
    if not isinstance(policies, list) or len(policies) != 4:
        raise ValueError("Provide SLA targets for all four priorities")
    incoming = {}
    for item in policies:
        if not isinstance(item, dict):
            raise ValueError("Each SLA policy must be an object")
        priority = item.get("priority")
        if priority not in JOB_PRIORITIES or priority in incoming:
            raise ValueError("Invalid or duplicate SLA priority")
        try:
            minutes = int(item.get("target_minutes"))
        except (TypeError, ValueError):
            raise ValueError("SLA target minutes must be a whole number")
        if minutes < 15 or minutes > 525600:
            raise ValueError("SLA targets must be between 15 minutes and 365 days")
        incoming[priority] = minutes
    if set(incoming) != JOB_PRIORITIES:
        raise ValueError("Provide SLA targets for low, normal, high and urgent")
    for priority, minutes in incoming.items():
        row = ServiceJobSLAPolicy.query.filter_by(
            business_id=business.id, priority=priority).first()
        if row:
            row.target_minutes, row.is_active = minutes, True
        else:
            db.session.add(ServiceJobSLAPolicy(
                business_id=business.id, priority=priority,
                target_minutes=minutes, is_active=True))
    db.session.commit()
    return get_business_sla_policies(business)


def get_sla_summary(business):
    jobs = ServiceJob.query.filter(
        ServiceJob.business_id == business.id,
        ServiceJob.status.notin_(["delivered", "cancelled"]),
        ServiceJob.sla_due_at.isnot(None)).all()
    now = datetime.now(timezone.utc)
    overdue = sum(1 for job in jobs if get_sla_state(job, now)["sla_status"] == "overdue")
    due_soon = sum(1 for job in jobs if 0 <= get_sla_state(job, now)["sla_remaining_minutes"] <= 240)
    return {"active_jobs_with_sla": len(jobs), "on_track": len(jobs)-overdue,
            "due_soon_within_4_hours": due_soon, "overdue": overdue}


# --------------------------------------------------
# VALIDATION HELPERS
# --------------------------------------------------

def parse_uuid(value, field_name):
    try:
        return uuid.UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        raise ValueError(f"Invalid {field_name}")


def parse_amount(value, field_name):
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError(f"Invalid {field_name}")

    if not amount.is_finite() or amount < 0:
        raise ValueError(
            f"{field_name} must be a non-negative amount"
        )

    if amount > Decimal("9999999999.99"):
        raise ValueError(f"{field_name} is too large")

    try:
        return amount.quantize(Decimal("0.01"))
    except InvalidOperation:
        raise ValueError(f"Invalid {field_name}")


def parse_datetime(value, field_name):
    if value in (None, ""):
        return None

    if not isinstance(value, str):
        raise ValueError(f"Invalid {field_name}")

    try:
        parsed = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )
    except ValueError:
        raise ValueError(
            f"{field_name} must be a valid ISO date and time"
        )

    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)

    return parsed


def validate_text(data, key, required=False, max_length=5000):
    value = data.get(key)

    if value is None:
        if required:
            raise ValueError(
                f"{key.replace('_', ' ').title()} is required"
            )
        return None

    if not isinstance(value, str):
        raise ValueError(
            f"Invalid {key.replace('_', ' ')}"
        )

    value = value.strip()

    if required and not value:
        raise ValueError(
            f"{key.replace('_', ' ').title()} is required"
        )

    if len(value) > max_length:
        raise ValueError(
            f"{key.replace('_', ' ').title()} is too long"
        )

    return value or None


def validate_choice(value, allowed_values, field_name):
    if not isinstance(value, str):
        raise ValueError(f"Invalid {field_name}")

    if value not in allowed_values:
        raise ValueError(f"Invalid {field_name}")

    return value


def validate_accessories(accessories):
    if not isinstance(accessories, list):
        raise ValueError("Accessories must be a list")

    if len(accessories) > 50:
        raise ValueError("Maximum 50 accessories are allowed")

    cleaned = []

    for item in accessories:
        if not isinstance(item, str):
            raise ValueError("Invalid accessories list")

        item = item.strip()

        if not item or len(item) > 100:
            raise ValueError("Invalid accessories list")

        cleaned.append(item)

    return cleaned


# --------------------------------------------------
# JOB NUMBER GENERATION
# --------------------------------------------------

def generate_job_number(business_id):
    return (
        f"BP-{datetime.now(timezone.utc):%y%m%d}-"
        f"{secrets.token_hex(3).upper()}"
    )


# --------------------------------------------------
# CUSTOMER AND TECHNICIAN VALIDATION
# --------------------------------------------------

def validate_customer(customer_id, business):
    customer_uuid = parse_uuid(
        customer_id,
        "customer ID"
    )

    customer = Customer.query.filter_by(
        id=customer_uuid,
        business_id=business.id,
        is_active=True,
    ).first()

    if not customer:
        raise ValueError(
            "Customer not found or inactive in this business"
        )

    return customer


def validate_technician(technician_id, business):
    if technician_id in (None, ""):
        return None

    technician_uuid = parse_uuid(
        technician_id,
        "technician ID"
    )

    technician = (
        User.query
        .join(
            BusinessMember,
            BusinessMember.user_id == User.id,
        )
        .filter(
            User.id == technician_uuid,
            User.is_active.is_(True),
            BusinessMember.business_id == business.id,
            BusinessMember.is_active.is_(True),
            BusinessMember.role == "technician",
        )
        .first()
    )

    if not technician:
        raise ValueError(
            "Selected user is not an active technician "
            "in this business"
        )

    return technician


SERVICE_MODES = {"workshop", "on_site"}


def validate_service_mode(data, business, current_job=None):
    mode = data.get(
        "service_mode",
        current_job.service_mode if current_job else "workshop"
    )

    mode = validate_choice(
        mode,
        SERVICE_MODES,
        "service mode"
    )

    if mode == "workshop" and not business.supports_workshop:
        raise ValueError(
            "This business does not support workshop services"
        )

    if mode == "on_site" and not business.supports_on_site:
        raise ValueError(
            "This business does not support on-site services"
        )

    if "service_address" in data:
        address = validate_text(
            data,
            "service_address",
            required=(mode == "on_site"),
            max_length=2000,
        )
    elif current_job:
        address = current_job.service_address
    else:
        address = None

    if mode == "on_site" and not address:
        raise ValueError(
            "Service address is required for on-site jobs"
        )

    if mode == "workshop":
        address = None
        scheduled_visit_at = None
    elif "scheduled_visit_at" in data:
        scheduled_visit_at = parse_datetime(
            data.get("scheduled_visit_at"),
            "Scheduled visit date"
        )
    elif current_job:
        scheduled_visit_at = current_job.scheduled_visit_at
    else:
        scheduled_visit_at = None

    return mode, address, scheduled_visit_at

# --------------------------------------------------
# SERIALIZATION
# --------------------------------------------------

def serialize_job(job):
    return {
        "id": str(job.id),
        "business_id": str(job.business_id),

        "customer_id": str(job.customer_id),
        "customer_name": (
            job.customer.customer_name
            if job.customer else None
        ),
        "customer_phone": (
            job.customer.phone
            if job.customer else None
        ),

        "job_number": job.job_number,
        "job_category": job.job_category,
        "device_type": job.device_type,
        "brand": job.brand,
        "model": job.model,
        "serial_number": job.serial_number,
        "imei_number": job.imei_number,

        "reported_issue": job.reported_issue,
        "diagnosis": job.diagnosis,
        "repair_notes": job.repair_notes,

        "accessories": job.accessories or [],

        "priority": job.priority,
        "status": job.status,
        "service_latitude": (
            float(job.service_latitude)
            if job.service_latitude is not None else None
        ),
        "service_longitude": (
            float(job.service_longitude)
            if job.service_longitude is not None else None
        ),

        "assigned_technician_id": (
            str(job.assigned_technician_id)
            if job.assigned_technician_id else None
        ),

        "technician_name": (
            job.technician.full_name
            if job.technician else None
        ),

        "estimated_cost": float(job.estimated_cost or 0),
        "final_cost": float(job.final_cost or 0),
        "advance_amount": float(job.advance_amount or 0),

        "expected_delivery_at": (
            job.expected_delivery_at.isoformat()
            if job.expected_delivery_at else None
        ),

        **get_sla_state(job),

        "completed_at": (
            job.completed_at.isoformat()
            if job.completed_at else None
        ),

        "delivered_at": (
            job.delivered_at.isoformat()
            if job.delivered_at else None
        ),

        "service_category_id": (
            str(job.service_category_id)
            if job.service_category_id else None
        ),

        "service_mode": job.service_mode or "workshop",

        "service_address": job.service_address,

        "scheduled_visit_at": (
            job.scheduled_visit_at.isoformat()
            if job.scheduled_visit_at else None
        ),
        "visit_status": job.visit_status or "not_scheduled",

        "custom_field_values": get_service_job_custom_field_values(job),

        "created_by": str(job.created_by),

        "created_at": (
            job.created_at.isoformat()
            if job.created_at else None
        ),

        "updated_at": (
            job.updated_at.isoformat()
            if job.updated_at else None
        ),
    }


def serialize_history(item):
    return {
        "id": str(item.id),
        "old_status": item.old_status,
        "new_status": item.new_status,
        "notes": item.notes,
        "changed_by": str(item.changed_by),
        "created_at": (
            item.created_at.isoformat()
            if item.created_at else None
        ),
    }

def validate_service_coordinates(data, current_job=None):
    latitude = data.get(
        "service_latitude",
        current_job.service_latitude if current_job else None,
    )
    longitude = data.get(
        "service_longitude",
        current_job.service_longitude if current_job else None,
    )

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

    if latitude < Decimal("-90") or latitude > Decimal("90"):
        raise ValueError("Service latitude must be between -90 and 90")

    if longitude < Decimal("-180") or longitude > Decimal("180"):
        raise ValueError("Service longitude must be between -180 and 180")

    return latitude, longitude
# --------------------------------------------------
# CREATE SERVICE JOB
# --------------------------------------------------

def create_service_job(data, business, user):

    customer_id = data.get("customer_id")

    if not customer_id:
        raise ValueError("Customer is required")

    customer = validate_customer(
        customer_id,
        business,
    )

    job_category = validate_text(
        data,
        "job_category",
        required=True,
        max_length=80,
    )

    device_type = validate_text(
        data,
        "device_type",
        required=True,
        max_length=100,
    )

    reported_issue = validate_text(
        data,
        "reported_issue",
        required=True,
    )

    priority = validate_choice(
        data.get("priority", "normal"),
        JOB_PRIORITIES,
        "job priority",
    )

    accessories = validate_accessories(
        data.get("accessories", [])
    )

    technician = validate_technician(
        data.get("assigned_technician_id"),
        business,
    )

    estimated_cost = parse_amount(
        data.get("estimated_cost", 0),
        "Estimated cost",
    )

    advance_amount = parse_amount(
        data.get("advance_amount", 0),
        "Advance amount",
    )

    if advance_amount > estimated_cost:
        raise ValueError(
            "Advance amount cannot exceed estimated cost"
        )

    service_category_id = data.get("service_category_id")

    if service_category_id:
        service_category_id = parse_uuid(
            service_category_id,
            "service category ID"
        )
    else:
        service_category_id = None

    service_mode, service_address, scheduled_visit_at = (
        validate_service_mode(data, business)
    )

    visit_status = (
        "scheduled"
        if service_mode == "on_site" and scheduled_visit_at
        else "not_scheduled"
    )

    if service_mode == "on_site":
        service_latitude, service_longitude = (
            validate_service_coordinates(data)
        )
    else:
        service_latitude = None
        service_longitude = None

    job = ServiceJob(
        business_id=business.id,
        customer_id=customer.id,
        service_category_id=service_category_id,
        service_mode=service_mode,
        service_address=service_address,
        scheduled_visit_at=scheduled_visit_at,
        visit_status=visit_status,
        service_latitude=service_latitude,
        service_longitude=service_longitude,

        job_number=generate_job_number(business.id),

        job_category=job_category,
        device_type=device_type,

        brand=validate_text(
            data, "brand", max_length=100
        ),

        model=validate_text(
            data, "model", max_length=100
        ),

        serial_number=validate_text(
            data, "serial_number", max_length=120
        ),

        imei_number=validate_text(
            data, "imei_number", max_length=30
        ),

        reported_issue=reported_issue,

        diagnosis=None,
        repair_notes=None,

        accessories=accessories,

        priority=priority,
        status="received",

        assigned_technician_id=(
            technician.id if technician else None
        ),

        estimated_cost=estimated_cost,
        final_cost=Decimal("0.00"),
        advance_amount=advance_amount,

        expected_delivery_at=parse_datetime(
            data.get("expected_delivery_at"),
            "Expected delivery date",
        ),

        sla_target_minutes=get_sla_target_minutes(business.id, priority),
        sla_due_at=(
            datetime.now(timezone.utc)
            + timedelta(minutes=get_sla_target_minutes(business.id, priority))
        ),

        created_by=user.id,
    )

    db.session.add(job)
    db.session.flush()

    save_service_job_custom_fields(
        service_job=job,
        incoming_values=data.get("custom_field_values", {}),
    )

    history = ServiceJobStatusHistory(
        business_id=business.id,
        service_job_id=job.id,
        old_status=None,
        new_status="received",
        notes="Job created",
        changed_by=user.id,
    )

    db.session.add(history)

    publish_automation_event(
        business_id=business.id,
        event_type="service_job.created",
        payload=_build_service_job_event_payload(job),
        aggregate_type="service_job",
        aggregate_id=job.id,
    )

    db.session.commit()

    return job


# --------------------------------------------------
# LIST SERVICE JOBS
# --------------------------------------------------

def get_service_jobs(
    business,
    user,
    role,
    search="",
    status="all",
    priority="all",
    page=1,
    per_page=10,
):

    query = ServiceJob.query.filter_by(
        business_id=business.id
    )

    # Technicians can only see their assigned jobs.
    if role == "technician":
        query = query.filter_by(
            assigned_technician_id=user.id
        )

    elif role not in {"owner", "manager"}:
        raise ValueError("Invalid business role")

    if status != "all":
        status = validate_choice(
            status,
            JOB_STATUSES,
            "job status",
        )
        query = query.filter_by(status=status)

    if priority != "all":
        priority = validate_choice(
            priority,
            JOB_PRIORITIES,
            "job priority",
        )
        query = query.filter_by(priority=priority)

    if search:
        if not isinstance(search, str):
            raise ValueError("Invalid search value")

        search = search.strip()

        if len(search) > 100:
            raise ValueError("Search text is too long")

        if search:
            pattern = f"%{search}%"

            query = query.outerjoin(
                Customer,
                ServiceJob.customer_id == Customer.id,
            ).filter(
                or_(
                    ServiceJob.job_number.ilike(pattern),
                    ServiceJob.device_type.ilike(pattern),
                    ServiceJob.brand.ilike(pattern),
                    ServiceJob.model.ilike(pattern),
                    Customer.customer_name.ilike(pattern),
                    Customer.phone.ilike(pattern),
                )
            )

    total = query.count()

    jobs = (
        query
        .order_by(ServiceJob.created_at.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )

    return {
        "jobs": [
            serialize_job(job)
            for job in jobs
        ],

        "pagination": {
            "page": page,
            "per_page": per_page,
            "total": total,
            "pages": (
                (total + per_page - 1) // per_page
            ),
        },
    }


# --------------------------------------------------
# GET SINGLE SERVICE JOB
# --------------------------------------------------

def get_service_job(job_id, business, user, role):

    query = ServiceJob.query.filter_by(
        id=job_id,
        business_id=business.id,
    )

    if role == "technician":
        query = query.filter_by(
            assigned_technician_id=user.id
        )

    elif role not in {"owner", "manager"}:
        return None

    return query.first()


# --------------------------------------------------
# UPDATE SERVICE JOB
# --------------------------------------------------

def update_service_job(
    job,
    data,
    business,
    user,
    role,
):
    previous_assigned_technician_id = job.assigned_technician_id

    manager_fields = {
        "customer_id",
        "job_category",
        "device_type",
        "brand",
        "model",
        "serial_number",
        "imei_number",
        "reported_issue",
        "service_latitude",
        "service_longitude",
        "accessories",
        "priority",
        "assigned_technician_id",
        "estimated_cost",
        "final_cost",
        "service_mode",
        "service_address",
        "scheduled_visit_at",
        "advance_amount",
        "expected_delivery_at",
        "service_category_id",
        "custom_field_values",
        
    }

    technician_fields = {
        "diagnosis",
        "repair_notes",
    }



    if role in {"owner", "manager"}:
        allowed = manager_fields | technician_fields
    elif role == "technician":
        allowed = technician_fields
    else:
        raise ValueError("Invalid business role")

    unknown = (
        set(data.keys())
        - allowed
        - {"status", "status_notes"}
    )

    if unknown:
        raise ValueError(
            "Unsupported fields: "
            + ", ".join(sorted(unknown))
        )

    # Customer validation
    if "customer_id" in data:
        customer = validate_customer(
            data["customer_id"],
            business,
        )
        job.customer_id = customer.id

    # Text fields
    text_fields = {
        "job_category": 80,
        "device_type": 100,
        "brand": 100,
        "model": 100,
        "serial_number": 120,
        "imei_number": 30,
        "reported_issue": 5000,
        "diagnosis": 5000,
        "repair_notes": 5000,
    }

    required_fields = {
        "job_category",
        "device_type",
        "reported_issue",
    }

    for key, max_length in text_fields.items():
        if key in data:
            value = validate_text(
                data,
                key,
                required=key in required_fields,
                max_length=max_length,
            )

            setattr(job, key, value)

    # Accessories
    if "accessories" in data:
        job.accessories = validate_accessories(
            data["accessories"]
        )

    # Priority
    if "priority" in data:
        job.priority = validate_choice(
            data["priority"],
            JOB_PRIORITIES,
            "job priority",
        )
        job.sla_target_minutes = get_sla_target_minutes(
            business.id, job.priority
        )
        job.sla_due_at = datetime.now(timezone.utc) + timedelta(
            minutes=job.sla_target_minutes
        )

    # Technician assignment
    if "assigned_technician_id" in data:
        technician = validate_technician(
            data["assigned_technician_id"],
            business,
        )

        job.assigned_technician_id = (
            technician.id if technician else None
        )

    # Costs
    if "estimated_cost" in data:
        job.estimated_cost = parse_amount(
            data["estimated_cost"],
            "Estimated cost",
        )

    if "final_cost" in data:
        job.final_cost = parse_amount(
            data["final_cost"],
            "Final cost",
        )

    if "advance_amount" in data:
        job.advance_amount = parse_amount(
            data["advance_amount"],
            "Advance amount",
        )

    if job.estimated_cost is not None:
        if job.advance_amount > job.estimated_cost:
            raise ValueError(
                "Advance amount cannot exceed estimated cost"
            )

    # Expected delivery
    if "expected_delivery_at" in data:
        job.expected_delivery_at = parse_datetime(
            data["expected_delivery_at"],
            "Expected delivery date",
        )


    # Service category
    if "service_category_id" in data:
        category_id = data["service_category_id"]

        if category_id in (None, ""):
            job.service_category_id = None
        else:
            job.service_category_id = parse_uuid(
                category_id,
                "service category ID"
            )


    # Workshop / on-site service configuration.
    service_fields = {
        "service_mode",
        "service_address",
        "scheduled_visit_at",
    }

    previous_service_mode = job.service_mode
    if service_fields.intersection(data.keys()):
        requested_mode = data.get("service_mode", job.service_mode)

        # Once an on-site visit has started, changing the service mode
        # would discard an active visit workflow and its audit context.
        if (
            requested_mode != job.service_mode
            and job.service_mode == "on_site"
            and job.visit_status not in {None, "not_scheduled", "scheduled"}
        ):
            raise ValueError(
                "Service mode cannot be changed after the on-site visit has started"
            )

        (
            job.service_mode,
            job.service_address,
            job.scheduled_visit_at,
        ) = validate_service_mode(
            data,
            business,
            current_job=job,
        )

    # Synchronize visit scheduling status and stop any stale GPS tracking
    # when an on-site job is converted to a workshop job.
    if job.service_mode == "workshop":
        if previous_service_mode == "on_site":
            live_location = TechnicianLiveLocation.query.filter_by(
                business_id=business.id,
                service_job_id=job.id,
            ).with_for_update().first()
            if live_location and live_location.is_tracking:
                live_location.is_tracking = False
                live_location.stopped_at = datetime.now(timezone.utc)
        job.visit_status = "not_scheduled"

    elif job.scheduled_visit_at is None:
        if job.visit_status == "scheduled":
            job.visit_status = "not_scheduled"

    elif job.visit_status == "not_scheduled":
        job.visit_status = "scheduled"

    # Map coordinates are only applicable to on-site jobs.
    if job.service_mode == "workshop":
        job.service_latitude = None
        job.service_longitude = None

    elif (
        "service_latitude" in data
        or "service_longitude" in data
    ):
        (
            job.service_latitude,
            job.service_longitude,
        ) = validate_service_coordinates(
            data,
            current_job=job,
        )

    # Status notes
    status_notes = data.get("status_notes")

    if status_notes is not None:
        if not isinstance(status_notes, str):
            raise ValueError("Invalid status notes")

        status_notes = status_notes.strip()

        if len(status_notes) > 1000:
            raise ValueError("Status notes are too long")

    # Status transition
    if "status" in data:
        change_job_status(
            job=job,
            new_status=data["status"],
            notes=status_notes,
            user=user,
            role=role,
        )

    if (
        "custom_field_values" in data
        or "service_category_id" in data
    ):
        save_service_job_custom_fields(
            service_job=job,
            incoming_values=data.get("custom_field_values", {}),
        )

    if (
        "assigned_technician_id" in data
        and previous_assigned_technician_id != job.assigned_technician_id
    ):
        payload = _build_service_job_event_payload(job)

        payload["assignment"] = {
            "previous_technician_id": (
                str(previous_assigned_technician_id)
                if previous_assigned_technician_id
                else None
            ),
            "new_technician_id": (
                str(job.assigned_technician_id)
                if job.assigned_technician_id
                else None
            ),
        }

        publish_automation_event(
            business_id=business.id,
            event_type="service_job.assignment_changed",
            payload=payload,
            aggregate_type="service_job",
            aggregate_id=job.id,
        )

    db.session.commit()

    return job


# --------------------------------------------------
# STATUS TRANSITIONS
# --------------------------------------------------

def change_job_status(
    job,
    new_status,
    notes,
    user,
    role,
):

    new_status = validate_choice(
        new_status,
        JOB_STATUSES,
        "job status",
    )

    if job.status == new_status:
        raise ValueError(
            "Job already has this status"
        )

    allowed_transitions = {
        "received": {
            "diagnosing",
            "cancelled",
        },

        "diagnosing": {
            "waiting_for_parts",
            "in_repair",
            "cancelled",
        },

        "waiting_for_parts": {
            "in_repair",
            "cancelled",
        },

        "in_repair": {
            "waiting_for_parts",
            "quality_check",
            "cancelled",
        },

        "quality_check": {
            "in_repair",
            "ready_for_delivery",
        },

        "ready_for_delivery": {
            "delivered",
            "in_repair",
        },

        "delivered": set(),
        "cancelled": set(),
    }

    if new_status not in allowed_transitions.get(
        job.status, set()
    ):
        raise ValueError(
            f"Cannot change job from "
            f"{job.status} to {new_status}"
        )

    # Technicians may progress repair work, but business-level decisions
    # (cancellation, delivery readiness, and delivery) remain with managers.
    technician_transitions = {
        "received": {"diagnosing"},
        "diagnosing": {"waiting_for_parts", "in_repair"},
        "waiting_for_parts": {"in_repair"},
        "in_repair": {"waiting_for_parts", "quality_check"},
        "quality_check": {"in_repair"},
    }

    if role == "technician":
        allowed_for_technician = technician_transitions.get(
            job.status, set()
        )
        if new_status not in allowed_for_technician:
            raise PermissionError(
                "Technicians can update repair progress only. "
                "Only owners or managers can approve jobs for delivery, "
                "cancel, or deliver jobs."
            )
    elif role not in {"owner", "manager"}:
        raise ValueError("Invalid business role")

    old_status = job.status

    job.status = new_status

    now = datetime.now(timezone.utc)

    if new_status == "ready_for_delivery":
        job.completed_at = now

    if new_status == "delivered":
        job.delivered_at = now

    history = ServiceJobStatusHistory(
        business_id=job.business_id,
        service_job_id=job.id,
        old_status=old_status,
        new_status=new_status,
        notes=notes,
        changed_by=user.id,
    )

    db.session.add(history)

    payload = _build_service_job_event_payload(job)

    payload["status_change"] = {
        "old_status": old_status,
        "new_status": new_status,
    }

    publish_automation_event(
        business_id=job.business_id,
        event_type="service_job.status_changed",
        payload=payload,
        aggregate_type="service_job",
        aggregate_id=job.id,
    )


# --------------------------------------------------
# JOB STATUS HISTORY
# --------------------------------------------------

def get_job_history(job, business):

    history = (
        ServiceJobStatusHistory.query
        .filter_by(
            business_id=business.id,
            service_job_id=job.id,
        )
        .order_by(
            ServiceJobStatusHistory.created_at.desc()
        )
        .all()
    )

    return [
        serialize_history(item)
        for item in history
    ]
