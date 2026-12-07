"""Add reusable job checklist templates and per-job checklist snapshots."""

from alembic import op
import sqlalchemy as sa


revision = "20261204_checklists"
down_revision = "20261203_email_otp"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "job_checklist_templates",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.String(length=500), nullable=True),
        sa.Column("job_category", sa.String(length=80), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"]),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("business_id", "name", name="uq_job_checklist_template_business_name"),
    )
    op.create_index("ix_job_checklist_templates_business_id", "job_checklist_templates", ["business_id"])

    op.create_table(
        "job_checklist_template_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("template_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("instructions", sa.String(length=500), nullable=True),
        sa.Column("is_required", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["template_id"], ["job_checklist_templates.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_job_checklist_template_items_template_id", "job_checklist_template_items", ["template_id"])

    op.create_table(
        "service_job_checklist_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("service_job_id", sa.Uuid(), nullable=False),
        sa.Column("source_template_id", sa.Uuid(), nullable=True),
        sa.Column("source_template_item_id", sa.Uuid(), nullable=True),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("instructions", sa.String(length=500), nullable=True),
        sa.Column("is_required", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("is_completed", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("completion_notes", sa.String(length=1000), nullable=True),
        sa.Column("completed_by", sa.Uuid(), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"]),
        sa.ForeignKeyConstraint(["service_job_id"], ["service_jobs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_template_id"], ["job_checklist_templates.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["completed_by"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_service_job_checklist_items_business_id", "service_job_checklist_items", ["business_id"])
    op.create_index("ix_service_job_checklist_items_service_job_id", "service_job_checklist_items", ["service_job_id"])
    op.create_index("ix_service_job_checklist_business_job_order", "service_job_checklist_items", ["business_id", "service_job_id", "sort_order"])


def downgrade():
    op.drop_index("ix_service_job_checklist_business_job_order", table_name="service_job_checklist_items")
    op.drop_index("ix_service_job_checklist_items_service_job_id", table_name="service_job_checklist_items")
    op.drop_index("ix_service_job_checklist_items_business_id", table_name="service_job_checklist_items")
    op.drop_table("service_job_checklist_items")
    op.drop_index("ix_job_checklist_template_items_template_id", table_name="job_checklist_template_items")
    op.drop_table("job_checklist_template_items")
    op.drop_index("ix_job_checklist_templates_business_id", table_name="job_checklist_templates")
    op.drop_table("job_checklist_templates")
