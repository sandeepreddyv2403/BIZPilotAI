import uuid
from datetime import datetime, timezone
from app.extensions import db


def utc_now():
    return datetime.now(timezone.utc)


class ServiceReminder(db.Model):
    __tablename__ = "service_reminders"

    id = db.Column(db.Uuid, primary_key=True, default=uuid.uuid4)
    business_id = db.Column(db.Uuid, db.ForeignKey("businesses.id"), nullable=False, index=True)
    customer_id = db.Column(db.Uuid, db.ForeignKey("customers.id"), nullable=False, index=True)
    service_job_id = db.Column(db.Uuid, db.ForeignKey("service_jobs.id"), nullable=True, index=True)
    created_by = db.Column(db.Uuid, db.ForeignKey("users.id"), nullable=False)
    title = db.Column(db.String(180), nullable=False)
    note = db.Column(db.Text, nullable=True)
    due_at = db.Column(db.DateTime(timezone=True), nullable=False, index=True)
    status = db.Column(db.String(20), nullable=False, default="scheduled", index=True)
    email_status = db.Column(db.String(20), nullable=False, default="pending")
    email_communication_id = db.Column(db.Uuid, db.ForeignKey("customer_communication_logs.id"), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)
    completed_at = db.Column(db.DateTime(timezone=True), nullable=True)

    customer = db.relationship("Customer", lazy="joined")
    service_job = db.relationship("ServiceJob", lazy="joined")

    __table_args__ = (
        db.CheckConstraint("status IN ('scheduled', 'completed', 'cancelled')", name="ck_service_reminder_status"),
        db.CheckConstraint("email_status IN ('pending', 'queued', 'sent', 'failed', 'skipped')", name="ck_service_reminder_email_status"),
        db.Index("ix_service_reminder_due_status", "status", "due_at"),
    )
