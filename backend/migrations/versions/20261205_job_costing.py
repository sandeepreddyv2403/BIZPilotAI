"""Add itemized cost tracking to service jobs."""
from alembic import op
import sqlalchemy as sa

revision = "20261205_job_costing"
down_revision = "20261204_checklists"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "service_job_cost_entries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("service_job_id", sa.Uuid(), nullable=False),
        sa.Column("category", sa.String(length=20), nullable=False),
        sa.Column("description", sa.String(length=240), nullable=False),
        sa.Column("quantity", sa.Numeric(10, 2), nullable=False),
        sa.Column("unit_cost", sa.Numeric(12, 2), nullable=False),
        sa.Column("total_cost", sa.Numeric(14, 2), nullable=False),
        sa.Column("notes", sa.String(length=1000), nullable=True),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("category IN ('parts', 'labour', 'other')", name="ck_job_cost_category"),
        sa.CheckConstraint("quantity > 0", name="ck_job_cost_quantity_positive"),
        sa.CheckConstraint("unit_cost >= 0 AND total_cost >= 0", name="ck_job_cost_amounts_nonnegative"),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"]),
        sa.ForeignKeyConstraint(["service_job_id"], ["service_jobs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"]),
        sa.ForeignKeyConstraint(["updated_by"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_service_job_cost_entries_business_id", "service_job_cost_entries", ["business_id"])
    op.create_index("ix_service_job_cost_entries_service_job_id", "service_job_cost_entries", ["service_job_id"])
    op.create_index("ix_service_job_cost_entries_category", "service_job_cost_entries", ["category"])


def downgrade():
    op.drop_index("ix_service_job_cost_entries_category", table_name="service_job_cost_entries")
    op.drop_index("ix_service_job_cost_entries_service_job_id", table_name="service_job_cost_entries")
    op.drop_index("ix_service_job_cost_entries_business_id", table_name="service_job_cost_entries")
    op.drop_table("service_job_cost_entries")
