
import uuid
from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, Index

from app.extensions import db


def utc_now():
    return datetime.now(timezone.utc)


class CustomerMessageTemplate(db.Model):
    __tablename__ = "customer_message_templates"

    id = db.Column(db.Uuid, primary_key=True, default=uuid.uuid4)

    business_id = db.Column(
        db.Uuid,
        db.ForeignKey("businesses.id"),
        nullable=False,
        index=True,
    )

    name = db.Column(db.String(150), nullable=False)
    event_type = db.Column(db.String(100), nullable=False)

    # email, whatsapp, sms
    channel = db.Column(db.String(20), nullable=False)

    language = db.Column(db.String(10), nullable=False, default="en")

    subject_template = db.Column(db.String(250), nullable=True)
    body_template = db.Column(db.Text, nullable=False)

    is_active = db.Column(db.Boolean, nullable=False, default=True)

    created_by = db.Column(
        db.Uuid,
        db.ForeignKey("users.id"),
        nullable=True,
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    __table_args__ = (
        CheckConstraint(
            "channel IN ('email', 'whatsapp', 'sms')",
            name="ck_customer_template_channel",
        ),
        Index(
            "ix_customer_template_business_event_channel",
            "business_id",
            "event_type",
            "channel",
        ),
    )


class CustomerCommunicationLog(db.Model):
    __tablename__ = "customer_communication_logs"

    id = db.Column(db.Uuid, primary_key=True, default=uuid.uuid4)

    business_id = db.Column(
        db.Uuid,
        db.ForeignKey("businesses.id"),
        nullable=False,
        index=True,
    )

    customer_id = db.Column(
        db.Uuid,
        db.ForeignKey("customers.id"),
        nullable=False,
        index=True,
    )

    service_job_id = db.Column(
        db.Uuid,
        db.ForeignKey("service_jobs.id"),
        nullable=True,
        index=True,
    )

    service_reminder_id = db.Column(
        db.Uuid,
        db.ForeignKey("service_reminders.id"),
        nullable=True,
        index=True,
    )

    template_id = db.Column(
        db.Uuid,
        db.ForeignKey("customer_message_templates.id"),
        nullable=True,
    )

    # Reference to the originating automation event.
    # Kept nullable so manually initiated messages are supported.
    source_event_id = db.Column(db.Uuid, nullable=True, index=True)

    event_type = db.Column(db.String(100), nullable=True)

    channel = db.Column(db.String(20), nullable=False)

    recipient = db.Column(db.String(200), nullable=False)

    subject = db.Column(db.String(250), nullable=True)
    message_body = db.Column(db.Text, nullable=False)

    # queued, sending, sent, delivered, failed
    status = db.Column(
        db.String(20),
        nullable=False,
        default="queued",
        index=True,
    )

    # Unique key prevents the same logical message being queued twice.
    idempotency_key = db.Column(
        db.String(200),
        nullable=False,
        unique=True,
    )

    provider_name = db.Column(db.String(80), nullable=True)
    provider_message_id = db.Column(db.String(200), nullable=True)
    provider_response = db.Column(db.JSON, nullable=True)

    attempt_count = db.Column(
        db.Integer,
        nullable=False,
        default=0,
    )

    next_attempt_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True,
    )

    sending_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True,
    )

    last_error = db.Column(db.Text, nullable=True)

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    sent_at = db.Column(db.DateTime(timezone=True), nullable=True)
    delivered_at = db.Column(db.DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint(
            "channel IN ('email', 'whatsapp', 'sms')",
            name="ck_customer_communication_channel",
        ),
        CheckConstraint(
            "status IN ('queued', 'sending', 'sent', 'delivered', 'failed')",
            name="ck_customer_communication_status",
        ),
        Index(
            "ix_customer_communication_business_status",
            "business_id",
            "status",
        ),
        Index(
            "ix_customer_communication_business_created",
            "business_id",
            "created_at",
        ),
    )
