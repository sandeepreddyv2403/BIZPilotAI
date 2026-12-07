import uuid
from datetime import datetime, timezone
from app.extensions import db


class ServiceJobCostEntry(db.Model):
    __tablename__ = "service_job_cost_entries"

    id = db.Column(db.Uuid, primary_key=True, default=uuid.uuid4)
    business_id = db.Column(db.Uuid, db.ForeignKey("businesses.id"), nullable=False, index=True)
    service_job_id = db.Column(db.Uuid, db.ForeignKey("service_jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    category = db.Column(db.String(20), nullable=False, index=True)  # parts, labour, other
    description = db.Column(db.String(240), nullable=False)
    quantity = db.Column(db.Numeric(10, 2), nullable=False, default=1)
    unit_cost = db.Column(db.Numeric(12, 2), nullable=False)
    total_cost = db.Column(db.Numeric(14, 2), nullable=False)
    notes = db.Column(db.String(1000), nullable=True)
    created_by = db.Column(db.Uuid, db.ForeignKey("users.id"), nullable=False)
    updated_by = db.Column(db.Uuid, db.ForeignKey("users.id"), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    service_job = db.relationship("ServiceJob", backref=db.backref("cost_entries", lazy="dynamic", cascade="all, delete-orphan"))
    creator = db.relationship("User", foreign_keys=[created_by])
    updater = db.relationship("User", foreign_keys=[updated_by])

    __table_args__ = (
        db.CheckConstraint("category IN ('parts', 'labour', 'other')", name="ck_job_cost_category"),
        db.CheckConstraint("quantity > 0", name="ck_job_cost_quantity_positive"),
        db.CheckConstraint("unit_cost >= 0 AND total_cost >= 0", name="ck_job_cost_amounts_nonnegative"),
    )
