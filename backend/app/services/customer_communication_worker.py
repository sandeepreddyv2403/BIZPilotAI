
from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, or_

from app.extensions import db
from app.models.customer_communication import CustomerCommunicationLog
from app.services.email_service import (
    send_email,
    build_customer_email_html,
)
from app.models.business import Business
from app.models.service_reminder import ServiceReminder


MAX_ATTEMPTS = 5
BATCH_SIZE = 20
STALE_SENDING_MINUTES = 15


def _now():
    return datetime.now(timezone.utc)


def _next_retry_time(attempt_count):
    """
    Exponential retry:
    1st failure: 1 minute
    2nd failure: 2 minutes
    3rd failure: 4 minutes
    4th failure: 8 minutes
    """
    delay_minutes = min(2 ** max(attempt_count - 1, 0), 60)

    return _now() + timedelta(minutes=delay_minutes)


def _claim_messages(limit):
    now = _now()
    stale_before = now - timedelta(
        minutes=STALE_SENDING_MINUTES
    )

    eligible = or_(
        and_(
            CustomerCommunicationLog.status == "queued",
            or_(
                CustomerCommunicationLog.next_attempt_at.is_(None),
                CustomerCommunicationLog.next_attempt_at <= now,
            ),
        ),
        and_(
            CustomerCommunicationLog.status == "sending",
            CustomerCommunicationLog.sending_at <= stale_before,
        ),
    )

    messages = (
        CustomerCommunicationLog.query
        .filter(
            CustomerCommunicationLog.channel == "email",
            eligible,
        )
        .order_by(CustomerCommunicationLog.created_at.asc())
        .limit(limit)
        .with_for_update(skip_locked=True)
        .all()
    )

    claimed_ids = []

    for message in messages:
        message.status = "sending"
        message.sending_at = now
        message.attempt_count += 1

        claimed_ids.append(message.id)

    # Release database locks before making external SMTP calls.
    db.session.commit()

    return claimed_ids



def _send_one_message(message_id):
    message = db.session.get(
        CustomerCommunicationLog,
        message_id,
    )

    if not message or message.status != "sending":
        return "skipped"

    recipient = message.recipient
    subject = message.subject or "Update from BizPilot AI"
    body = message.message_body
    attempt_count = message.attempt_count

    try:
        business = db.session.get(
            Business,
            message.business_id,
        )

        html_body = build_customer_email_html(
            subject=subject,
            body=body,
            business=business,
        )

        send_email(
            to_address=recipient,
            subject=subject,
            body=body,
            html_body=html_body,
        )

        message.status = "sent"
        if message.service_reminder_id:
            reminder = db.session.get(ServiceReminder, message.service_reminder_id)
            if reminder:
                reminder.email_status = "sent"
        message.sent_at = _now()
        message.sending_at = None
        message.next_attempt_at = None
        message.last_error = None
        message.provider_name = "smtp"
        message.provider_response = {
            "status": "accepted_by_smtp"
        }

        db.session.commit()
        return "sent"

    except Exception as exc:
        db.session.rollback()

        message = db.session.get(
            CustomerCommunicationLog,
            message_id,
        )

        if not message:
            return "missing"

        message.sending_at = None
        message.last_error = str(exc)[:2000]

        if attempt_count >= MAX_ATTEMPTS:
            message.status = "failed"
            message.next_attempt_at = None
        else:
            message.status = "queued"
            message.next_attempt_at = _next_retry_time(
                attempt_count
            )

        if message.service_reminder_id and message.status == "failed":
            reminder = db.session.get(ServiceReminder, message.service_reminder_id)
            if reminder:
                reminder.email_status = "failed"
        db.session.commit()

        return (
            "failed"
            if message.status == "failed"
            else "retry"
        )



def process_customer_communication_batch(limit=BATCH_SIZE):
    """
    Process queued customer emails.

    Must run inside an active Flask application context.
    PostgreSQL SKIP LOCKED allows multiple workers to run safely.
    """

    limit = max(1, min(int(limit), 100))

    summary = {
        "claimed": 0,
        "sent": 0,
        "retry": 0,
        "failed": 0,
        "skipped": 0,
        "errors": [],
    }

    try:
        claimed_ids = _claim_messages(limit)
        summary["claimed"] = len(claimed_ids)

    except Exception:
        db.session.rollback()
        raise

    for message_id in claimed_ids:
        try:
            result = _send_one_message(message_id)

            if result in summary:
                summary[result] += 1

        except Exception as exc:
            db.session.rollback()
            summary["errors"].append(str(exc)[:500])

    return summary
