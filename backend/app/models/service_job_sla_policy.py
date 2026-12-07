from datetime import datetime, timezone

from app.extensions import db


class ServiceJobSLAPolicy(db.Model):
    __tablename__ = "service_job_sla_policies"

    id = db.Column(db.Integer, primary_key=True)
    business_id = db.Column(
        db.Uuid, db.ForeignKey("businesses.id"), nullable=False, index=True
    )
    priority = db.Column(db.String(20), nullable=False)
    target_minutes = db.Column(db.Integer, nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True, server_default="true")
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        db.UniqueConstraint(
            "business_id", "priority",
            name="uq_service_job_sla_business_priority",
        ),
        db.CheckConstraint(
            "target_minutes > 0",
            name="ck_service_job_sla_target_minutes_positive",
        ),
    )
