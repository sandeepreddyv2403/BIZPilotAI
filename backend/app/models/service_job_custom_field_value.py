
import uuid

from datetime import datetime, timezone

from app.extensions import db


class ServiceJobCustomFieldValue(db.Model):

    __tablename__ = "service_job_custom_field_values"

    id = db.Column(
        db.Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )

    business_id = db.Column(
        db.Uuid,
        db.ForeignKey("businesses.id"),
        nullable=False,
        index=True,
    )

    service_job_id = db.Column(
        db.Uuid,
        db.ForeignKey("service_jobs.id"),
        nullable=False,
        index=True,
    )

    field_definition_id = db.Column(
        db.Uuid,
        db.ForeignKey("business_custom_field_definitions.id"),
        nullable=False,
        index=True,
    )

    value = db.Column(
        db.JSON,
        nullable=True,
    )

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

    service_job = db.relationship(
        "ServiceJob",
        back_populates="custom_field_values",
    )

    field_definition = db.relationship(
        "BusinessCustomFieldDefinition",
        lazy="joined",
    )

    __table_args__ = (
        db.UniqueConstraint(
            "service_job_id",
            "field_definition_id",
            name="uq_job_custom_field_value",
        ),
    )
