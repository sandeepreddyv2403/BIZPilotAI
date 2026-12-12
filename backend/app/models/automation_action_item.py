import uuid
from datetime import datetime, timezone
from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc)


class AutomationActionItem(db.Model):
    __tablename__ = "automation_action_items"

    id = db.Column(db.Uuid, primary_key=True, default=uuid.uuid4)
    business_id = db.Column(db.Uuid, db.ForeignKey("businesses.id"), nullable=False, index=True)
    workflow_id = db.Column(db.Uuid, db.ForeignKey("automation_workflows.id"), nullable=False, index=True)
    execution_id = db.Column(db.Uuid, db.ForeignKey("automation_executions.id", ondelete="CASCADE"), nullable=False, index=True)
    action_type = db.Column(db.String(30), nullable=False)
    recipient_user_id = db.Column(db.Uuid, db.ForeignKey("users.id"), nullable=True, index=True)
    title = db.Column(db.String(180), nullable=False)
    message = db.Column(db.Text, nullable=False, default="")
    metadata_json = db.Column(db.JSON, nullable=False, default=dict)
    due_at = db.Column(db.DateTime(timezone=True), nullable=True)
    is_read = db.Column(db.Boolean, nullable=False, default=False)
    push_sent_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    __table_args__ = (
        db.CheckConstraint("action_type IN ('notification', 'task')", name="ck_automation_action_item_type"),
    )
