import uuid
from datetime import datetime, timezone
from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc)


class AutomationTemplate(db.Model):
    __tablename__ = "automation_templates"

    id = db.Column(db.String(80), primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    category = db.Column(db.String(60), nullable=False, default="general")
    definition = db.Column(db.JSON, nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    version = db.Column(db.Integer, nullable=False, default=1)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


class AutomationWorkflow(db.Model):
    __tablename__ = "automation_workflows"

    id = db.Column(db.Uuid, primary_key=True, default=uuid.uuid4)
    business_id = db.Column(db.Uuid, db.ForeignKey("businesses.id"), nullable=False, index=True)
    template_id = db.Column(db.String(80), db.ForeignKey("automation_templates.id"), nullable=True)
    name = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    source_type = db.Column(db.String(20), nullable=False, default="custom")
    trigger_type = db.Column(db.String(100), nullable=False)
    workflow_definition = db.Column(db.JSON, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="draft", index=True)
    is_archived = db.Column(db.Boolean, nullable=False, default=False, index=True)
    created_by = db.Column(db.Uuid, db.ForeignKey("users.id"), nullable=False)
    updated_by = db.Column(db.Uuid, db.ForeignKey("users.id"), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    template = db.relationship("AutomationTemplate", lazy="joined")

    __table_args__ = (
        db.CheckConstraint("source_type IN ('template', 'custom')", name="ck_automation_workflow_source"),
        db.CheckConstraint("status IN ('draft', 'active', 'paused')", name="ck_automation_workflow_status"),
        db.Index("ix_automation_workflow_business_status", "business_id", "status"),
    )


class AutomationExecution(db.Model):
    __tablename__ = "automation_executions"

    id = db.Column(db.Uuid, primary_key=True, default=uuid.uuid4)
    business_id = db.Column(db.Uuid, db.ForeignKey("businesses.id"), nullable=False, index=True)
    workflow_id = db.Column(db.Uuid, db.ForeignKey("automation_workflows.id"), nullable=False, index=True)
    event_id = db.Column(db.Uuid, nullable=True)
    status = db.Column(db.String(20), nullable=False, default="queued", index=True)
    attempt_count = db.Column(db.Integer, nullable=False, default=0)
    started_at = db.Column(db.DateTime(timezone=True), nullable=True)
    completed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    error_message = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    workflow = db.relationship("AutomationWorkflow", lazy="joined")

    __table_args__ = (
        db.CheckConstraint("status IN ('queued', 'running', 'success', 'failed', 'skipped')", name="ck_automation_execution_status"),
        db.Index("ix_automation_execution_business_created", "business_id", "created_at"),
        db.Index("uq_automation_execution_workflow_event", "workflow_id", "event_id", unique=True),
    )


class AutomationExecutionStep(db.Model):
    __tablename__ = "automation_execution_steps"

    id = db.Column(db.Uuid, primary_key=True, default=uuid.uuid4)
    business_id = db.Column(db.Uuid, db.ForeignKey("businesses.id"), nullable=False, index=True)
    execution_id = db.Column(db.Uuid, db.ForeignKey("automation_executions.id", ondelete="CASCADE"), nullable=False, index=True)
    step_key = db.Column(db.String(100), nullable=False)
    step_type = db.Column(db.String(30), nullable=False)
    status = db.Column(db.String(20), nullable=False)
    input_data = db.Column(db.JSON, nullable=False, default=dict)
    output_data = db.Column(db.JSON, nullable=False, default=dict)
    error_message = db.Column(db.Text, nullable=True)
    started_at = db.Column(db.DateTime(timezone=True), nullable=True)
    completed_at = db.Column(db.DateTime(timezone=True), nullable=True)


class AutomationEventOutbox(db.Model):
    __tablename__ = "automation_event_outbox"

    id = db.Column(db.Uuid, primary_key=True, default=uuid.uuid4)
    business_id = db.Column(db.Uuid, db.ForeignKey("businesses.id"), nullable=False, index=True)
    event_type = db.Column(db.String(100), nullable=False, index=True)
    aggregate_type = db.Column(db.String(60), nullable=True)
    aggregate_id = db.Column(db.String(80), nullable=True)
    event_payload = db.Column(db.JSON, nullable=False, default=dict)
    status = db.Column(db.String(20), nullable=False, default="pending", index=True)
    retry_count = db.Column(db.Integer, nullable=False, default=0)
    next_retry_at = db.Column(db.DateTime(timezone=True), nullable=True)
    processed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    __table_args__ = (
        db.CheckConstraint("status IN ('pending', 'processing', 'processed', 'failed')", name="ck_automation_outbox_status"),
        db.Index("ix_automation_outbox_pending", "status", "created_at"),
    )


class AutomationAuditLog(db.Model):
    __tablename__ = "automation_audit_logs"

    id = db.Column(db.Uuid, primary_key=True, default=uuid.uuid4)
    business_id = db.Column(db.Uuid, db.ForeignKey("businesses.id"), nullable=False, index=True)
    workflow_id = db.Column(db.Uuid, db.ForeignKey("automation_workflows.id"), nullable=True, index=True)
    actor_user_id = db.Column(db.Uuid, db.ForeignKey("users.id"), nullable=False)
    action = db.Column(db.String(40), nullable=False)
    details = db.Column(db.JSON, nullable=False, default=dict)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
