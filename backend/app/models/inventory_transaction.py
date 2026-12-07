
import uuid
from datetime import datetime, timezone

from app.extensions import db


class InventoryTransaction(db.Model):
    __tablename__ = "inventory_transactions"

    id = db.Column(db.Uuid, primary_key=True, default=uuid.uuid4)

    business_id = db.Column(
        db.Uuid,
        db.ForeignKey("businesses.id"),
        nullable=False,
        index=True,
    )

    inventory_item_id = db.Column(
        db.Uuid,
        db.ForeignKey("inventory_items.id"),
        nullable=False,
        index=True,
    )

    service_job_id = db.Column(
        db.Uuid,
        db.ForeignKey("service_jobs.id"),
        nullable=True,
        index=True,
    )

    stock_request_id = db.Column(
        db.Uuid,
        db.ForeignKey("stock_requests.id"),
        nullable=True,
        index=True,
    )

    transaction_type = db.Column(
        db.String(20),
        nullable=False,
        index=True,
    )

    # Positive for stock received, negative for stock issued.
    # Adjustments can be positive or negative.
    quantity_change = db.Column(
        db.Numeric(12, 2),
        nullable=False,
    )

    quantity_before = db.Column(
        db.Numeric(12, 2),
        nullable=False,
    )

    quantity_after = db.Column(
        db.Numeric(12, 2),
        nullable=False,
    )

    unit_cost = db.Column(
        db.Numeric(12, 2),
        nullable=False,
        default=0,
    )

    total_cost = db.Column(
        db.Numeric(14, 2),
        nullable=False,
        default=0,
    )

    reference_number = db.Column(
        db.String(100),
        nullable=True,
    )

    notes = db.Column(db.Text, nullable=True)

    performed_by = db.Column(
        db.Uuid,
        db.ForeignKey("users.id"),
        nullable=False,
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )

    item = db.relationship(
        "InventoryItem",
        back_populates="transactions",
    )

    service_job = db.relationship("ServiceJob")

    stock_request = db.relationship(
        "StockRequest",
        back_populates="transactions",
    )

    performer = db.relationship(
        "User",
        foreign_keys=[performed_by],
    )

    __table_args__ = (
        db.CheckConstraint(
            "transaction_type IN ('stock_in', 'stock_out', 'adjustment')",
            name="ck_inventory_transaction_type",
        ),
        db.CheckConstraint(
            "quantity_before >= 0 AND quantity_after >= 0",
            name="ck_inventory_transaction_quantities",
        ),
        db.CheckConstraint(
            "unit_cost >= 0 AND total_cost >= 0",
            name="ck_inventory_transaction_costs",
        ),
        db.CheckConstraint(
            "quantity_after = quantity_before + quantity_change",
            name="ck_inventory_transaction_balance",
        ),
        db.Index(
            "ix_inventory_transaction_business_date",
            "business_id",
            "created_at",
        ),
    )
