"""Add automation runtime action items and execution idempotency."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20261202_runtime"
down_revision = "20261202_auto"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "automation_action_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("business_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("businesses.id"), nullable=False),
        sa.Column("workflow_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("automation_workflows.id"), nullable=False),
        sa.Column("execution_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("automation_executions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("action_type", sa.String(30), nullable=False),
        sa.Column("recipient_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("title", sa.String(180), nullable=False),
        sa.Column("message", sa.Text(), nullable=False, server_default=""),
        sa.Column("metadata_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("action_type IN ('notification', 'task')", name="ck_automation_action_item_type"),
    )
    op.create_index("ix_automation_action_items_business_id", "automation_action_items", ["business_id"])
    op.create_index("ix_automation_action_items_workflow_id", "automation_action_items", ["workflow_id"])
    op.create_index("ix_automation_action_items_execution_id", "automation_action_items", ["execution_id"])
    op.create_index("ix_automation_action_items_recipient_user_id", "automation_action_items", ["recipient_user_id"])
    op.create_index("uq_automation_execution_workflow_event", "automation_executions", ["workflow_id", "event_id"], unique=True)


def downgrade():
    op.drop_index("uq_automation_execution_workflow_event", table_name="automation_executions")
    op.drop_table("automation_action_items")
