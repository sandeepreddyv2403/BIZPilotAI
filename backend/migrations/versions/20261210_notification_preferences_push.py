"""Add per-user notification preferences and Expo device tokens."""
from alembic import op
import sqlalchemy as sa

revision = "20261210_notification_push"
down_revision = "20261209_service_reminders"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "notification_preferences",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("push_jobs", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("push_expenses", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("push_inventory", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("push_reminders", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("push_general", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("business_id", "user_id", name="uq_notification_preference_business_user"),
    )
    op.create_index("ix_notification_preferences_business_id", "notification_preferences", ["business_id"])
    op.create_index("ix_notification_preferences_user_id", "notification_preferences", ["user_id"])

    op.create_table(
        "expo_push_tokens",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("expo_push_token", sa.String(length=255), nullable=False),
        sa.Column("device_id", sa.String(length=180), nullable=True),
        sa.Column("platform", sa.String(length=20), nullable=False, server_default="unknown"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("platform IN ('ios', 'android', 'web', 'unknown')", name="ck_expo_push_token_platform"),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("expo_push_token"),
        sa.UniqueConstraint("business_id", "user_id", "device_id", name="uq_expo_token_business_user_device"),
    )
    op.create_index("ix_expo_push_tokens_business_id", "expo_push_tokens", ["business_id"])
    op.create_index("ix_expo_push_tokens_user_id", "expo_push_tokens", ["user_id"])

    op.add_column(
        "automation_action_items",
        sa.Column("push_sent_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_automation_action_items_push_sent_at", "automation_action_items", ["push_sent_at"])


def downgrade():
    op.drop_index("ix_automation_action_items_push_sent_at", table_name="automation_action_items")
    op.drop_column("automation_action_items", "push_sent_at")
    op.drop_index("ix_expo_push_tokens_user_id", table_name="expo_push_tokens")
    op.drop_index("ix_expo_push_tokens_business_id", table_name="expo_push_tokens")
    op.drop_table("expo_push_tokens")
    op.drop_index("ix_notification_preferences_user_id", table_name="notification_preferences")
    op.drop_index("ix_notification_preferences_business_id", table_name="notification_preferences")
    op.drop_table("notification_preferences")
