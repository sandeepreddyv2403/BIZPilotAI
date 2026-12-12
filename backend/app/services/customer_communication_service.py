
import re
import uuid

from app.extensions import db
from app.models.customer import Customer
from app.models.service_job import ServiceJob
from app.models.customer_communication import (
    CustomerMessageTemplate,
    CustomerCommunicationLog,
)


SUPPORTED_CHANNELS = {"email", "whatsapp", "sms"}


def _to_uuid(value, field_name):
    if isinstance(value, uuid.UUID):
        return value

    try:
        return uuid.UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        raise ValueError(f"Invalid {field_name}")


def _get_nested_value(context, path):
    value = context

    for key in path.split("."):
        if not isinstance(value, dict):
            return ""

        value = value.get(key)

    return "" if value is None else str(value)

JOB_STATUS_LABELS = {
    "received": "Job Received",
    "confirmed": "Job Confirmed",
    "in_repair": "Repair In Progress",
    "repair_in_progress": "Repair In Progress",
    "waiting_for_parts": "Waiting for Parts",
    "quality_check": "Quality Check",
    "ready_for_delivery": "Ready for Delivery",
    "delivered": "Successfully Delivered",
    "cancelled": "Job Cancelled",
}


def _format_job_status(value):
    if not value:
        return "Status Not Available"

    normalized = str(value).strip().lower()

    return JOB_STATUS_LABELS.get(
        normalized,
        normalized.replace("_", " ").title(),
    )

def render_customer_template(template_text, context):
    if not isinstance(template_text, str):
        return ""

    pattern = re.compile(r"\{\{\s*([a-zA-Z0-9_.]+)\s*\}\}")

    def replace_placeholder(match):
        path = match.group(1)
        value = _get_nested_value(context, path)

        if path == "job.status":
            return _format_job_status(value)

        return value

    return pattern.sub(replace_placeholder, template_text)

def _get_customer_recipient(customer, channel):
    if channel == "email":
        recipient = (customer.email or "").strip()

    elif channel in {"whatsapp", "sms"}:
        recipient = (customer.phone or "").strip()

    else:
        raise ValueError("Unsupported communication channel")

    if not recipient:
        raise ValueError(
            f"Customer does not have a valid {channel} contact"
        )

    return recipient


def queue_customer_message(
    business_id,
    customer_id,
    template_id,
    service_job_id=None,
    source_event_id=None,
    event_payload=None,
    idempotency_key=None,
):
    """
    Create a customer communication record.

    This function does not send messages and does not commit.
    The caller controls the transaction.
    """

    business_id = _to_uuid(business_id, "business ID")
    customer_id = _to_uuid(customer_id, "customer ID")
    template_id = _to_uuid(template_id, "template ID")

    if service_job_id is not None:
        service_job_id = _to_uuid(
            service_job_id,
            "service job ID",
        )

    if source_event_id is not None:
        source_event_id = _to_uuid(
            source_event_id,
            "source event ID",
        )

    customer = Customer.query.filter_by(
        id=customer_id,
        business_id=business_id,
        is_active=True,
    ).first()

    if not customer:
        raise ValueError("Customer not found in this business")

    job = None

    if service_job_id:
        job = ServiceJob.query.filter_by(
            id=service_job_id,
            business_id=business_id,
            customer_id=customer_id,
        ).first()

        if not job:
            raise ValueError(
                "Service job does not belong to this customer and business"
            )

    template = CustomerMessageTemplate.query.filter_by(
        id=template_id,
        business_id=business_id,
        is_active=True,
    ).first()

    if not template:
        raise ValueError("Active message template not found")

    channel = template.channel

    if channel not in SUPPORTED_CHANNELS:
        raise ValueError("Unsupported communication channel")

    # SMS and WhatsApp remain disabled until customer consent and
    # opt-out handling are implemented.
    if channel in {"whatsapp", "sms"}:
        raise ValueError(
            "WhatsApp and SMS delivery require customer consent support"
        )

    recipient = _get_customer_recipient(customer, channel)

    if not idempotency_key:
        if source_event_id:
            idempotency_key = (
                f"customer-message:{source_event_id}:"
                f"{template.id}:{customer.id}:{channel}"
            )
        else:
            idempotency_key = (
                f"customer-message:manual:{uuid.uuid4()}"
            )

    if len(idempotency_key) > 200:
        raise ValueError("Idempotency key is too long")

    existing = CustomerCommunicationLog.query.filter_by(
        idempotency_key=idempotency_key,
    ).first()

    if existing:
        if existing.business_id != business_id:
            raise ValueError("Communication key belongs to another business")

        return existing

    context = {
        "customer": {
            "id": str(customer.id),
            "name": customer.customer_name,
            "email": customer.email or "",
            "phone": customer.phone or "",
        },
        "job": {},
        "technician": {},
    }

    if job:
        context["job"] = {
            "id": str(job.id),
            "job_number": job.job_number,
            "status": job.status,
            "priority": job.priority,
            "device_type": job.device_type,
            "brand": job.brand or "",
            "model": job.model or "",
            "reported_issue": job.reported_issue,
            "expected_delivery_at": (
                job.expected_delivery_at.isoformat()
                if job.expected_delivery_at
                else ""
            ),
        }

    if job.technician:
        context["technician"] = {
            "id": str(job.technician.id),
            "name": job.technician.full_name,
        }

    if isinstance(event_payload, dict):
        for section in ("customer", "job", "technician"):
            supplied = event_payload.get(section)

            if isinstance(supplied, dict):
                context[section].update(supplied)

    subject = render_customer_template(
        template.subject_template or "",
        context,
    )

    body = render_customer_template(
        template.body_template,
        context,
    )

    if not body.strip():
        raise ValueError("Rendered customer message cannot be empty")

    communication = CustomerCommunicationLog(
        business_id=business_id,
        customer_id=customer_id,
        service_job_id=service_job_id,
        template_id=template.id,
        source_event_id=source_event_id,
        event_type=template.event_type,
        channel=channel,
        recipient=recipient,
        subject=subject or None,
        message_body=body,
        status="queued",
        idempotency_key=idempotency_key,
    )

    db.session.add(communication)
    return communication



def queue_messages_for_event(
    business_id,
    event_type,
    customer_id,
    service_job_id=None,
    source_event_id=None,
    event_payload=None,
):
    """
    Queue active email templates matching an event.

    Messages are inserted into the caller's transaction.
    No provider calls or commits happen here.
    """

    business_id = _to_uuid(business_id, "business ID")
    customer_id = _to_uuid(customer_id, "customer ID")

    customer = Customer.query.filter_by(
        id=customer_id,
        business_id=business_id,
        is_active=True,
    ).first()

    if not customer:
        raise ValueError("Customer not found in this business")

    # No email address means there is no email recipient.
    # Do not fail the entire automation event for this reason.
    if not (customer.email or "").strip():
        return []

    templates = CustomerMessageTemplate.query.filter_by(
        business_id=business_id,
        event_type=event_type,
        channel="email",
        is_active=True,
    ).all()

    queued = []

    for template in templates:
        communication = queue_customer_message(
            business_id=business_id,
            customer_id=customer_id,
            template_id=template.id,
            service_job_id=service_job_id,
            source_event_id=source_event_id,
            event_payload=event_payload,
        )

        queued.append(communication)

    return queued

