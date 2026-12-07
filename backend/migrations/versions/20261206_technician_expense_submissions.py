"""Add technician expense submissions and approval workflow."""
from alembic import op
import sqlalchemy as sa

revision = "20261206_technician_expenses"
down_revision = "20261205_job_costing"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "technician_expense_submissions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("service_job_id", sa.Uuid(), nullable=False),
        sa.Column("technician_id", sa.Uuid(), nullable=False),
        sa.Column("category", sa.String(length=20), nullable=False),
        sa.Column("description", sa.String(length=240), nullable=False),
        sa.Column("quantity", sa.Numeric(10, 2), nullable=False),
        sa.Column("unit_cost", sa.Numeric(12, 2), nullable=False),
        sa.Column("total_cost", sa.Numeric(14, 2), nullable=False),
        sa.Column("notes", sa.String(length=1000), nullable=True),
        sa.Column("receipt_reference", sa.String(length=500), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
        sa.Column("review_notes", sa.String(length=1000), nullable=True),
        sa.Column("reviewed_by", sa.Uuid(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approved_cost_entry_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("category IN ('parts', 'labour', 'other')", name="ck_tech_expense_category"),
        sa.CheckConstraint("status IN ('pending', 'approved', 'rejected')", name="ck_tech_expense_status"),
        sa.CheckConstraint("quantity > 0", name="ck_tech_expense_quantity_positive"),
        sa.CheckConstraint("unit_cost >= 0 AND total_cost >= 0", name="ck_tech_expense_amounts_nonnegative"),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"]),
        sa.ForeignKeyConstraint(["service_job_id"], ["service_jobs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["technician_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["reviewed_by"], ["users.id"]),
        sa.ForeignKeyConstraint(["approved_cost_entry_id"], ["service_job_cost_entries.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("approved_cost_entry_id", name="uq_tech_expense_approved_cost_entry"),
    )
    op.create_index("ix_technician_expense_submissions_business_id", "technician_expense_submissions", ["business_id"])
    op.create_index("ix_technician_expense_submissions_service_job_id", "technician_expense_submissions", ["service_job_id"])
    op.create_index("ix_technician_expense_submissions_technician_id", "technician_expense_submissions", ["technician_id"])
    op.create_index("ix_technician_expense_submissions_status", "technician_expense_submissions", ["status"])
    op.create_index("ix_tech_expense_business_status_created", "technician_expense_submissions", ["business_id", "status", "created_at"])


def downgrade():
    op.drop_index("ix_tech_expense_business_status_created", table_name="technician_expense_submissions")
    op.drop_index("ix_technician_expense_submissions_status", table_name="technician_expense_submissions")
    op.drop_index("ix_technician_expense_submissions_technician_id", table_name="technician_expense_submissions")
    op.drop_index("ix_technician_expense_submissions_service_job_id", table_name="technician_expense_submissions")
    op.drop_index("ix_technician_expense_submissions_business_id", table_name="technician_expense_submissions")
    op.drop_table("technician_expense_submissions")
