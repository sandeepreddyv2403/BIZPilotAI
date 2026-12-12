from datetime import datetime, timezone
from sqlalchemy import and_
from app.extensions import db
from app.models.service_reminder import ServiceReminder
from app.models.customer_communication import CustomerCommunicationLog
from app.models.business import Business
from app.services.automation.event_publisher import publish_automation_event


def queue_due_service_reminders(limit=50):
    """Queue one idempotent email for each due reminder. Called by workers-run."""
    now = datetime.now(timezone.utc)
    rows = (ServiceReminder.query.filter(
        ServiceReminder.status == "scheduled",
        ServiceReminder.due_at <= now,
        ServiceReminder.email_status == "pending",
    ).order_by(ServiceReminder.due_at.asc()).limit(max(1, min(int(limit), 100))).with_for_update(skip_locked=True, of=ServiceReminder).all())
    queued = 0
    for reminder in rows:
        customer = reminder.customer
        publish_automation_event(
            business_id=reminder.business_id, event_type="service_reminder.due",
            aggregate_type="service_reminder", aggregate_id=reminder.id,
            payload={"reminder": {
                "id": str(reminder.id), "title": reminder.title,
                "customer_id": str(reminder.customer_id),
                "customer_name": customer.customer_name if customer else None,
                "service_job_id": str(reminder.service_job_id) if reminder.service_job_id else None,
                "job_number": reminder.service_job.job_number if reminder.service_job else None,
                "due_at": reminder.due_at.isoformat() if reminder.due_at else None,
            }},
        )
        if not customer or not (customer.email or "").strip():
            reminder.email_status = "skipped"
            continue
        job_label = f" for service job {reminder.service_job.job_number}" if reminder.service_job else ""
        note = f"\n\n{reminder.note}" if reminder.note else ""
        business = db.session.get(Business, reminder.business_id)
        business_name = business.business_name if business else "our service team"
        body = (
            f"Hello {customer.customer_name},\n\n"
            f"This is a service reminder from {business_name}.\n"
            f"{reminder.title}{job_label}.{note}\n\n"
            "Please contact us to arrange your service.\n\n"
            "Thank you."
        )
        log = CustomerCommunicationLog(
            business_id=reminder.business_id,
            customer_id=reminder.customer_id,
            service_job_id=reminder.service_job_id,
            service_reminder_id=reminder.id,
            event_type="service_reminder.due",
            channel="email",
            recipient=customer.email.strip(),
            subject=reminder.title[:250],
            message_body=body,
            status="queued",
            idempotency_key=f"service-reminder:{reminder.id}",
        )
        db.session.add(log)
        db.session.flush()
        reminder.email_communication_id = log.id
        reminder.email_status = "queued"
        queued += 1
    db.session.commit()
    return queued
