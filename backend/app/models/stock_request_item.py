
import uuid
from datetime import datetime, timezone

from app.extensions import db


class StockRequestItem(db.Model):
    __tablename__ = "stock_request_items"

    id = db.Column(db.Uuid, primary_key=True, default=uuid.uuid4)

    stock_request_id = db.Column(
        db.Uuid,
        db.ForeignKey("stock_requests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    inventory_item_id = db.Column(
        db.Uuid,
        db.ForeignKey("inventory_items.id"),
        nullable=False,
        index=True,
    )

    requested_quantity = db.Column(
        db.Numeric(12, 2),
        nullable=False,
    )

    approved_quantity = db.Column(
        db.Numeric(12, 2),
        nullable=False,
        default=0,
    )

    issued_quantity = db.Column(
        db.Numeric(12, 2),
        nullable=False,
        default=0,
    )

    unit_cost_snapshot = db.Column(
        db.Numeric(12, 2),
        nullable=False,
    )

    notes = db.Column(db.String(500), nullable=True)

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    stock_request = db.relationship(
        "StockRequest",
        back_populates="items",
    )

    item = db.relationship(
        "InventoryItem",
        back_populates="request_items",
    )

    __table_args__ = (
        db.UniqueConstraint(
            "stock_request_id",
            "inventory_item_id",
            name="uq_stock_request_item",
        ),
        db.CheckConstraint(
            "requested_quantity > 0",
            name="ck_stock_request_requested_quantity",
        ),
        db.CheckConstraint(
            "approved_quantity >= 0 AND approved_quantity <= requested_quantity",
            name="ck_stock_request_approved_quantity",
        ),
        db.CheckConstraint(
            "issued_quantity >= 0 AND issued_quantity <= approved_quantity",
            name="ck_stock_request_issued_quantity",
        ),
        db.CheckConstraint(
            "unit_cost_snapshot >= 0",
            name="ck_stock_request_unit_cost",
        ),
    )
