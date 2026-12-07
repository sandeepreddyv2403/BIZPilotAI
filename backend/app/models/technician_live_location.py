import uuid

from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy import Index, UniqueConstraint

from app.extensions import db


class TechnicianLiveLocation(db.Model):
    __tablename__ = "technician_live_locations"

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
    )

    technician_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey("users.id"),
        nullable=False,
    )

    latitude = db.Column(db.Numeric(10, 7), nullable=False)
    longitude = db.Column(db.Numeric(10, 7), nullable=False)
    accuracy_m = db.Column(db.Numeric(10, 2), nullable=True)
    heading = db.Column(db.Numeric(7, 2), nullable=True)
    speed_mps = db.Column(db.Numeric(8, 2), nullable=True)

    is_tracking = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
    )

    started_at = db.Column(
        db.DateTime(timezone=True),
        server_default=db.func.now(),
        nullable=False,
    )

    last_updated_at = db.Column(
        db.DateTime(timezone=True),
        server_default=db.func.now(),
        onupdate=db.func.now(),
        nullable=False,
    )

    stopped_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True,
    )

    __table_args__ = (
        UniqueConstraint(
            "service_job_id",
            name="uq_technician_live_location_job",
        ),
        Index(
            "ix_live_location_business_tracking",
            "business_id",
            "is_tracking",
        ),
    )