
import uuid

from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy import Index

from app.extensions import db


class ServiceJobVisitHistory(db.Model):
    __tablename__ = "service_job_visit_history"

    id = db.Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    business_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey("businesses.id"),
        nullable=False,
        index=True,
    )

    service_job_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey("service_jobs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    technician_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey("users.id"),
        nullable=False,
    )

    previous_status = db.Column(
        db.String(30),
        nullable=True,
    )

    new_status = db.Column(
        db.String(30),
        nullable=False,
    )

    notes = db.Column(db.Text, nullable=True)

    # Technician GPS coordinates
    technician_latitude = db.Column(
        db.Numeric(10, 7),
        nullable=True,
    )

    technician_longitude = db.Column(
        db.Numeric(10, 7),
        nullable=True,
    )

    technician_location_accuracy_m = db.Column(
        db.Numeric(10, 2),
        nullable=True,
    )

    # Customer distance and geofence verification
    distance_from_customer_m = db.Column(
        db.Numeric(10, 2),
        nullable=True,
    )

    geofence_status = db.Column(
        db.String(20),
        nullable=True,
    )

    geofence_radius_m = db.Column(
        db.Integer,
        nullable=True,
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        server_default=db.func.now(),
        nullable=False,
    )

    __table_args__ = (
        Index(
            "ix_visit_history_job_created",
            "service_job_id",
            "created_at",
        ),
    )
