
from app.extensions import db
from app.models.customer_communication import CustomerMessageTemplate


DEFAULT_CUSTOMER_TEMPLATES = [
    {
        "name": "Job Created",
        "event_type": "service_job.created",
        "channel": "email",
        "language": "en",
        "subject_template": "Your service job {{job.job_number}} has been received",
        "body_template": (
            "Hello {{customer.name}},\n\n"
            "We have received your {{job.device_type}} for service.\n"
            "Your job number is {{job.job_number}}.\n"
            "Current status: {{job.status}}\n\n"
            "Thank you."
        ),
    },
    {
        "name": "Job Status Updated",
        "event_type": "service_job.status_changed",
        "channel": "email",
        "language": "en",
        "subject_template": "Update on your service job {{job.job_number}}",
        "body_template": (
            "Hello {{customer.name}},\n\n"
            "Your service job {{job.job_number}} has been updated.\n"
            "New status: {{job.status}}\n\n"
            "Thank you."
        ),
    },

    {
        "name": "Technician Assigned",
        "event_type": "service_job.assignment_changed",
        "channel": "email",
        "language": "en",
        "subject_template": (
            "Technician assigned to your service job {{job.job_number}}"
        ),
        "body_template": (
            "Hello {{customer.name}},\n\n"
            "A technician has been assigned to your service job.\n\n"
            "Job number: {{job.job_number}}\n"
            "Device: {{job.device_type}}\n"
            "Technician: {{technician.name}}\n"
            "Current status: {{job.status}}\n\n"
            "Our technician will work on your service request. "
            "We will keep you updated as the service progresses.\n\n"
            "Thank you."
        ),
    },

]


def ensure_default_customer_templates(business_id, created_by=None):
    created = 0

    for item in DEFAULT_CUSTOMER_TEMPLATES:
        existing = CustomerMessageTemplate.query.filter_by(
            business_id=business_id,
            event_type=item["event_type"],
            channel=item["channel"],
            name=item["name"],
        ).first()

        if existing:
            continue

        template = CustomerMessageTemplate(
            business_id=business_id,
            created_by=created_by,
            **item,
        )

        db.session.add(template)
        created += 1

    return created
