"""Add BizPilot automation foundation.

Revision ID: 20261202_auto
Revises: 0ab34bb200d1, ab71d8c42e90
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20261202_auto"
down_revision = ("0ab34bb200d1", "ab71d8c42e90")
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "automation_templates",
        sa.Column("id", sa.String(length=80), primary_key=True),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("category", sa.String(length=60), nullable=False),
        sa.Column("definition", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "automation_workflows",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("business_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("businesses.id"), nullable=False),
        sa.Column("template_id", sa.String(length=80), sa.ForeignKey("automation_templates.id"), nullable=True),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("source_type", sa.String(length=20), nullable=False),
        sa.Column("trigger_type", sa.String(length=100), nullable=False),
        sa.Column("workflow_definition", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("is_archived", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("source_type IN ('template', 'custom')", name="ck_automation_workflow_source"),
        sa.CheckConstraint("status IN ('draft', 'active', 'paused')", name="ck_automation_workflow_status"),
    )
    op.create_index("ix_automation_workflows_business_id", "automation_workflows", ["business_id"])
    op.create_index("ix_automation_workflows_status", "automation_workflows", ["status"])
    op.create_index("ix_automation_workflows_is_archived", "automation_workflows", ["is_archived"])
    op.create_index("ix_automation_workflow_business_status", "automation_workflows", ["business_id", "status"])

    op.create_table(
        "automation_executions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("business_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("businesses.id"), nullable=False),
        sa.Column("workflow_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("automation_workflows.id"), nullable=False),
        sa.Column("event_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('queued', 'running', 'success', 'failed', 'skipped')", name="ck_automation_execution_status"),
    )
    op.create_index("ix_automation_executions_business_id", "automation_executions", ["business_id"])
    op.create_index("ix_automation_executions_workflow_id", "automation_executions", ["workflow_id"])
    op.create_index("ix_automation_executions_status", "automation_executions", ["status"])
    op.create_index("ix_automation_execution_business_created", "automation_executions", ["business_id", "created_at"])

    op.create_table(
        "automation_execution_steps",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("business_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("businesses.id"), nullable=False),
        sa.Column("execution_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("automation_executions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("step_key", sa.String(length=100), nullable=False),
        sa.Column("step_type", sa.String(length=30), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("input_data", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("output_data", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_automation_execution_steps_business_id", "automation_execution_steps", ["business_id"])
    op.create_index("ix_automation_execution_steps_execution_id", "automation_execution_steps", ["execution_id"])

    op.create_table(
        "automation_event_outbox",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("business_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("businesses.id"), nullable=False),
        sa.Column("event_type", sa.String(length=100), nullable=False),
        sa.Column("aggregate_type", sa.String(length=60), nullable=True),
        sa.Column("aggregate_id", sa.String(length=80), nullable=True),
        sa.Column("event_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("retry_count", sa.Integer(), nullable=False),
        sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('pending', 'processing', 'processed', 'failed')", name="ck_automation_outbox_status"),
    )
    op.create_index("ix_automation_event_outbox_business_id", "automation_event_outbox", ["business_id"])
    op.create_index("ix_automation_event_outbox_event_type", "automation_event_outbox", ["event_type"])
    op.create_index("ix_automation_event_outbox_status", "automation_event_outbox", ["status"])
    op.create_index("ix_automation_outbox_pending", "automation_event_outbox", ["status", "created_at"])

    op.create_table(
        "automation_audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("business_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("businesses.id"), nullable=False),
        sa.Column("workflow_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("automation_workflows.id"), nullable=True),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("action", sa.String(length=40), nullable=False),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_automation_audit_logs_business_id", "automation_audit_logs", ["business_id"])
    op.create_index("ix_automation_audit_logs_workflow_id", "automation_audit_logs", ["workflow_id"])


def downgrade():
    op.drop_table("automation_audit_logs")
    op.drop_table("automation_event_outbox")
    op.drop_table("automation_execution_steps")
    op.drop_table("automation_executions")
    op.drop_table("automation_workflows")
    op.drop_table("automation_templates")
