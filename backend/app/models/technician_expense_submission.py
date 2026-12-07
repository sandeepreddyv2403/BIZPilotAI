import uuid
from datetime import datetime, timezone
from app.extensions import db


class TechnicianExpenseSubmission(db.Model):
    __tablename__ = "technician_expense_submissions"

    id = db.Column(db.Uuid, primary_key=True, default=uuid.uuid4)
    business_id = db.Column(db.Uuid, db.ForeignKey("businesses.id"), nullable=False, index=True)
    service_job_id = db.Column(db.Uuid, db.ForeignKey("service_jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    technician_id = db.Column(db.Uuid, db.ForeignKey("users.id"), nullable=False, index=True)

    category = db.Column(db.String(20), nullable=False)
    description = db.Column(db.String(240), nullable=False)
    quantity = db.Column(db.Numeric(10, 2), nullable=False, default=1)
    unit_cost = db.Column(db.Numeric(12, 2), nullable=False)
    total_cost = db.Column(db.Numeric(14, 2), nullable=False)
    notes = db.Column(db.String(1000), nullable=True)
    receipt_reference = db.Column(db.String(500), nullable=True)

    status = db.Column(db.String(20), nullable=False, default="pending", index=True)
    review_notes = db.Column(db.String(1000), nullable=True)
    reviewed_by = db.Column(db.Uuid, db.ForeignKey("users.id"), nullable=True)
    reviewed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    approved_cost_entry_id = db.Column(db.Uuid, db.ForeignKey("service_job_cost_entries.id"), nullable=True, unique=True)

    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    service_job = db.relationship("ServiceJob", foreign_keys=[service_job_id])
    technician = db.relationship("User", foreign_keys=[technician_id])
    reviewer = db.relationship("User", foreign_keys=[reviewed_by])
    approved_cost_entry = db.relationship("ServiceJobCostEntry", foreign_keys=[approved_cost_entry_id])

    __table_args__ = (
        db.CheckConstraint("category IN ('parts', 'labour', 'other')", name="ck_tech_expense_category"),
        db.CheckConstraint("status IN ('pending', 'approved', 'rejected')", name="ck_tech_expense_status"),
        db.CheckConstraint("quantity > 0", name="ck_tech_expense_quantity_positive"),
        db.CheckConstraint("unit_cost >= 0 AND total_cost >= 0", name="ck_tech_expense_amounts_nonnegative"),
        db.Index("ix_tech_expense_business_status_created", "business_id", "status", "created_at"),
    )
