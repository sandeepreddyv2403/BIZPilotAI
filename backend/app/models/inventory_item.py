
import uuid
from datetime import datetime, timezone

from app.extensions import db


class InventoryItem(db.Model):
    __tablename__ = "inventory_items"

    id = db.Column(db.Uuid, primary_key=True, default=uuid.uuid4)

    business_id = db.Column(
        db.Uuid,
        db.ForeignKey("businesses.id"),
        nullable=False,
        index=True,
    )

    category_id = db.Column(
        db.Uuid,
        db.ForeignKey("inventory_categories.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    supplier_id = db.Column(
        db.Uuid,
        db.ForeignKey("suppliers.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    sku = db.Column(db.String(80), nullable=True)
    part_name = db.Column(db.String(180), nullable=False)
    description = db.Column(db.Text, nullable=True)

    brand = db.Column(db.String(100), nullable=True)
    model_compatibility = db.Column(db.String(250), nullable=True)

    unit = db.Column(
        db.String(30),
        nullable=False,
        default="piece",
    )

    purchase_price = db.Column(
        db.Numeric(12, 2),
        nullable=False,
        default=0,
    )

    selling_price = db.Column(
        db.Numeric(12, 2),
        nullable=False,
        default=0,
    )

    quantity_on_hand = db.Column(
        db.Numeric(12, 2),
        nullable=False,
        default=0,
    )

    minimum_stock_level = db.Column(
        db.Numeric(12, 2),
        nullable=False,
        default=0,
    )

    is_active = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    category = db.relationship(
        "InventoryCategory",
        back_populates="items",
    )

    supplier = db.relationship(
        "Supplier",
        back_populates="items",
    )

    transactions = db.relationship(
        "InventoryTransaction",
        back_populates="item",
        lazy="dynamic",
    )

    request_items = db.relationship(
        "StockRequestItem",
        back_populates="item",
        lazy="dynamic",
    )

    __table_args__ = (
        db.UniqueConstraint(
            "business_id",
            "sku",
            name="uq_inventory_item_business_sku",
        ),
        db.CheckConstraint(
            "purchase_price >= 0 AND selling_price >= 0",
            name="ck_inventory_item_prices_nonnegative",
        ),
        db.CheckConstraint(
            "quantity_on_hand >= 0",
            name="ck_inventory_item_stock_nonnegative",
        ),
        db.CheckConstraint(
            "minimum_stock_level >= 0",
            name="ck_inventory_item_minimum_stock_nonnegative",
        ),
        db.Index(
            "ix_inventory_item_business_name",
            "business_id",
            "part_name",
        ),
    )
