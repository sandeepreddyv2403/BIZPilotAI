import uuid
from datetime import datetime, timezone
from app.extensions import db


class JobChecklistTemplate(db.Model):
    __tablename__ = "job_checklist_templates"

    id = db.Column(db.Uuid, primary_key=True, default=uuid.uuid4)
    business_id = db.Column(db.Uuid, db.ForeignKey("businesses.id"), nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    description = db.Column(db.String(500), nullable=True)
    job_category = db.Column(db.String(80), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True, server_default="true")
    created_by = db.Column(db.Uuid, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    items = db.relationship(
        "JobChecklistTemplateItem",
        back_populates="template",
        cascade="all, delete-orphan",
        order_by="JobChecklistTemplateItem.sort_order",
        lazy="select",
    )

    __table_args__ = (
        db.UniqueConstraint("business_id", "name", name="uq_job_checklist_template_business_name"),
    )


class JobChecklistTemplateItem(db.Model):
    __tablename__ = "job_checklist_template_items"

    id = db.Column(db.Uuid, primary_key=True, default=uuid.uuid4)
    template_id = db.Column(db.Uuid, db.ForeignKey("job_checklist_templates.id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(180), nullable=False)
    instructions = db.Column(db.String(500), nullable=True)
    is_required = db.Column(db.Boolean, nullable=False, default=True, server_default="true")
    sort_order = db.Column(db.Integer, nullable=False, default=0)

    template = db.relationship("JobChecklistTemplate", back_populates="items")


class ServiceJobChecklistItem(db.Model):
    __tablename__ = "service_job_checklist_items"

    id = db.Column(db.Uuid, primary_key=True, default=uuid.uuid4)
    business_id = db.Column(db.Uuid, db.ForeignKey("businesses.id"), nullable=False, index=True)
    service_job_id = db.Column(db.Uuid, db.ForeignKey("service_jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    source_template_id = db.Column(db.Uuid, db.ForeignKey("job_checklist_templates.id", ondelete="SET NULL"), nullable=True)
    source_template_item_id = db.Column(db.Uuid, nullable=True)
    title = db.Column(db.String(180), nullable=False)
    instructions = db.Column(db.String(500), nullable=True)
    is_required = db.Column(db.Boolean, nullable=False, default=True, server_default="true")
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    is_completed = db.Column(db.Boolean, nullable=False, default=False, server_default="false")
    completion_notes = db.Column(db.String(1000), nullable=True)
    completed_by = db.Column(db.Uuid, db.ForeignKey("users.id"), nullable=True)
    completed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        db.Index("ix_service_job_checklist_business_job_order", "business_id", "service_job_id", "sort_order"),
    )
