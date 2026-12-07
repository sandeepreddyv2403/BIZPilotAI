"""Add business SLA policies and per-job SLA deadline snapshots."""

from alembic import op
import sqlalchemy as sa


revision = "20261203_sla"
down_revision = "20261202_runtime"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "service_job_sla_policies",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("priority", sa.String(length=20), nullable=False),
        sa.Column("target_minutes", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"]),
        sa.UniqueConstraint("business_id", "priority", name="uq_service_job_sla_business_priority"),
        sa.CheckConstraint("target_minutes > 0", name="ck_service_job_sla_target_minutes_positive"),
    )
    op.create_index(
        "ix_service_job_sla_policies_business_id",
        "service_job_sla_policies", ["business_id"],
    )
    op.add_column("service_jobs", sa.Column("sla_due_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("service_jobs", sa.Column("sla_target_minutes", sa.Integer(), nullable=True))
    op.create_index("ix_service_jobs_sla_due_at", "service_jobs", ["sla_due_at"])
    op.execute(
        "UPDATE service_jobs SET sla_due_at = expected_delivery_at "
        "WHERE sla_due_at IS NULL AND expected_delivery_at IS NOT NULL"
    )


def downgrade():
    op.drop_index("ix_service_jobs_sla_due_at", table_name="service_jobs")
    op.drop_column("service_jobs", "sla_target_minutes")
    op.drop_column("service_jobs", "sla_due_at")
    op.drop_index("ix_service_job_sla_policies_business_id", table_name="service_job_sla_policies")
    op.drop_table("service_job_sla_policies")
