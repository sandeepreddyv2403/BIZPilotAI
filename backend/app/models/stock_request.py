
import uuid
from datetime import datetime, timezone

from app.extensions import db


class StockRequest(db.Model):
    __tablename__ = "stock_requests"

    id = db.Column(db.Uuid, primary_key=True, default=uuid.uuid4)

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

    technician_id = db.Column(
        db.Uuid,
        db.ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    status = db.Column(
        db.String(20),
        nullable=False,
        default="pending",
        index=True,
    )

    request_notes = db.Column(db.Text, nullable=True)
    review_notes = db.Column(db.Text, nullable=True)

    reviewed_by = db.Column(
        db.Uuid,
        db.ForeignKey("users.id"),
        nullable=True,
    )

    reviewed_at = db.Column(
        db.DateTime(timezone=True),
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

    service_job = db.relationship("ServiceJob")

    technician = db.relationship(
        "User",
        foreign_keys=[technician_id],
    )

    reviewer = db.relationship(
        "User",
        foreign_keys=[reviewed_by],
    )

    items = db.relationship(
        "StockRequestItem",
        back_populates="stock_request",
        cascade="all, delete-orphan",
        lazy="select",
    )

    transactions = db.relationship(
        "InventoryTransaction",
        back_populates="stock_request",
        lazy="select",
    )

    __table_args__ = (
        db.CheckConstraint(
            "status IN ('pending', 'approved', 'rejected')",
            name="ck_stock_request_status",
        ),
        db.Index(
            "ix_stock_request_business_status_date",
            "business_id",
            "status",
            "created_at",
        ),
    )
