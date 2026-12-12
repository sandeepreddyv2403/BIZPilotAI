"""Add customer service reminders and email linkage."""
from alembic import op
import sqlalchemy as sa

revision = "20261209_service_reminders"
down_revision = "a15f3f68b400"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "service_reminders",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("customer_id", sa.Uuid(), nullable=False),
        sa.Column("service_job_id", sa.Uuid(), nullable=True),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("email_status", sa.String(length=20), nullable=False),
        sa.Column("email_communication_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status IN ('scheduled', 'completed', 'cancelled')", name="ck_service_reminder_status"),
        sa.CheckConstraint("email_status IN ('pending', 'queued', 'sent', 'failed', 'skipped')", name="ck_service_reminder_email_status"),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"]),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"]),
        sa.ForeignKeyConstraint(["service_job_id"], ["service_jobs.id"]),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"]),
        sa.ForeignKeyConstraint(["email_communication_id"], ["customer_communication_logs.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_service_reminders_business_id", "service_reminders", ["business_id"])
    op.create_index("ix_service_reminders_customer_id", "service_reminders", ["customer_id"])
    op.create_index("ix_service_reminders_service_job_id", "service_reminders", ["service_job_id"])
    op.create_index("ix_service_reminders_due_at", "service_reminders", ["due_at"])
    op.create_index("ix_service_reminders_status", "service_reminders", ["status"])
    op.create_index("ix_service_reminder_due_status", "service_reminders", ["status", "due_at"])
    with op.batch_alter_table("customer_communication_logs") as batch_op:
        batch_op.add_column(sa.Column("service_reminder_id", sa.Uuid(), nullable=True))
        batch_op.create_foreign_key("fk_customer_communication_service_reminder", "service_reminders", ["service_reminder_id"], ["id"])
    op.create_index("ix_customer_communication_logs_service_reminder_id", "customer_communication_logs", ["service_reminder_id"])


def downgrade():
    op.drop_index("ix_customer_communication_logs_service_reminder_id", table_name="customer_communication_logs")
    with op.batch_alter_table("customer_communication_logs") as batch_op:
        batch_op.drop_constraint("fk_customer_communication_service_reminder", type_="foreignkey")
        batch_op.drop_column("service_reminder_id")
    op.drop_index("ix_service_reminder_due_status", table_name="service_reminders")
    for name in ["ix_service_reminders_status", "ix_service_reminders_due_at", "ix_service_reminders_service_job_id", "ix_service_reminders_customer_id", "ix_service_reminders_business_id"]:
        op.drop_index(name, table_name="service_reminders")
    op.drop_table("service_reminders")
