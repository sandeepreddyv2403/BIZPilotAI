
import uuid

from datetime import datetime, timezone

from app.extensions import db


class ServiceJob(db.Model):

    __tablename__ = "service_jobs"

    id = db.Column(
        db.Uuid,
        primary_key=True,
        default=uuid.uuid4
    )

    business_id = db.Column(
        db.Uuid,
        db.ForeignKey("businesses.id"),
        nullable=False,
        index=True
    )

    customer_id = db.Column(
        db.Uuid,
        db.ForeignKey("customers.id"),
        nullable=False,
        index=True
    )

    job_number = db.Column(
        db.String(40),
        nullable=False
    )

    # Job classification

    job_category = db.Column(
        db.String(80),
        nullable=False
    )

    device_type = db.Column(
        db.String(100),
        nullable=False
    )

    brand = db.Column(
        db.String(100),
        nullable=True
    )

    model = db.Column(
        db.String(100),
        nullable=True
    )

    serial_number = db.Column(
        db.String(120),
        nullable=True
    )

    imei_number = db.Column(
        db.String(30),
        nullable=True
    )

    # Reported problem and repair information

    reported_issue = db.Column(
        db.Text,
        nullable=False
    )

    diagnosis = db.Column(
        db.Text,
        nullable=True
    )

    repair_notes = db.Column(
        db.Text,
        nullable=True
    )

    accessories = db.Column(
        db.JSON,
        nullable=False,
        default=list
    )

    # Job management

    priority = db.Column(
        db.String(20),
        nullable=False,
        default="normal"
    )

    status = db.Column(
        db.String(30),
        nullable=False,
        default="received",
        index=True
    )

    assigned_technician_id = db.Column(
        db.Uuid,
        db.ForeignKey("users.id"),
        nullable=True,
        index=True
    )

    # Financial information

    estimated_cost = db.Column(
        db.Numeric(12, 2),
        nullable=False,
        default=0
    )

    final_cost = db.Column(
        db.Numeric(12, 2),
        nullable=False,
        default=0
    )

    advance_amount = db.Column(
        db.Numeric(12, 2),
        nullable=False,
        default=0
    )

    # Important dates

    expected_delivery_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True
    )

    # SLA deadline is a snapshot calculated when the job is created.
    # It is independent of the customer's expected delivery date.
    sla_due_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True,
        index=True,
    )

    sla_target_minutes = db.Column(
        db.Integer,
        nullable=True,
    )

    completed_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True
    )

    delivered_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True
    )

    # Ownership and timestamps

    created_by = db.Column(
        db.Uuid,
        db.ForeignKey("users.id"),
        nullable=False
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    updated_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    customer = db.relationship(
        "Customer",
        foreign_keys=[customer_id],
        lazy="joined",
    )

    technician = db.relationship(
        "User",
        foreign_keys=[assigned_technician_id],
        lazy="joined",
    )

    service_category_id = db.Column(
        db.Uuid,
        db.ForeignKey("business_service_categories.id"),
        nullable=True,
        index=True,
    )

    service_mode = db.Column(
        db.String(20),
        nullable=False,
        default="workshop",
    )

    service_address = db.Column(
        db.Text,
        nullable=True,
    )

    scheduled_visit_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True,
    )

    visit_status = db.Column(
        db.String(30),
        nullable=False,
        default="not_scheduled",
        server_default="not_scheduled",
    )

    service_latitude = db.Column(
        db.Numeric(10, 7),
        nullable=True,
    )

    service_longitude = db.Column(
        db.Numeric(10, 7),
        nullable=True,
    )

    custom_field_values = db.relationship(
        "ServiceJobCustomFieldValue",
        back_populates="service_job",
        cascade="all, delete-orphan",
        lazy="select",
    )

    service_category = db.relationship(
        "BusinessServiceCategory",
        foreign_keys=[service_category_id],
        lazy="joined",
    )

    __table_args__ = (
        db.UniqueConstraint(
            "business_id",
            "job_number",
            name="uq_service_job_business_number"
        ),

        db.CheckConstraint(
            "estimated_cost >= 0",
            name="ck_service_job_estimated_cost"
        ),

        db.CheckConstraint(
            "final_cost >= 0",
            name="ck_service_job_final_cost"
        ),

        db.CheckConstraint(
            "advance_amount >= 0",
            name="ck_service_job_advance_amount"
        ),

        db.Index(
            "ix_service_job_business_status",
            "business_id",
            "status"
        ),

        db.Index(
            "ix_service_job_business_created",
            "business_id",
            "created_at"
        )
    )


class ServiceJobStatusHistory(db.Model):

    __tablename__ = "service_job_status_history"

    id = db.Column(
        db.Uuid,
        primary_key=True,
        default=uuid.uuid4
    )

    business_id = db.Column(
        db.Uuid,
        db.ForeignKey("businesses.id"),
        nullable=False,
        index=True
    )

    service_job_id = db.Column(
        db.Uuid,
        db.ForeignKey("service_jobs.id"),
        nullable=False,
        index=True
    )

    old_status = db.Column(
        db.String(30),
        nullable=True
    )

    new_status = db.Column(
        db.String(30),
        nullable=False
    )

    notes = db.Column(
        db.Text,
        nullable=True
    )

    changed_by = db.Column(
        db.Uuid,
        db.ForeignKey("users.id"),
        nullable=False
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    __table_args__ = (
        db.Index(
            "ix_job_history_business_job_date",
            "business_id",
            "service_job_id",
            "created_at"
        ),
    )
