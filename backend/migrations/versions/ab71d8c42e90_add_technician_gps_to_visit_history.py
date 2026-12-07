"""add technician gps coordinates to visit history

Revision ID: ab71d8c42e90
Revises: 93206ca6fdd3
Create Date: 2026-11-30
"""
from alembic import op
import sqlalchemy as sa

revision = "ab71d8c42e90"
down_revision = "93206ca6fdd3"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("service_job_visit_history") as batch_op:
        batch_op.add_column(sa.Column("technician_latitude", sa.Numeric(10, 7), nullable=True))
        batch_op.add_column(sa.Column("technician_longitude", sa.Numeric(10, 7), nullable=True))
        batch_op.add_column(sa.Column("technician_location_accuracy_m", sa.Numeric(10, 2), nullable=True))


def downgrade():
    with op.batch_alter_table("service_job_visit_history") as batch_op:
        batch_op.drop_column("technician_location_accuracy_m")
        batch_op.drop_column("technician_longitude")
        batch_op.drop_column("technician_latitude")
