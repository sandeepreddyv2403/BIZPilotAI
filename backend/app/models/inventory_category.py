
import uuid
from datetime import datetime, timezone

from app.extensions import db


class InventoryCategory(db.Model):
    __tablename__ = "inventory_categories"

    id = db.Column(db.Uuid, primary_key=True, default=uuid.uuid4)

    business_id = db.Column(
        db.Uuid,
        db.ForeignKey("businesses.id"),
        nullable=False,
        index=True,
    )

    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(500), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)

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

    items = db.relationship(
        "InventoryItem",
        back_populates="category",
        lazy="select",
    )

    __table_args__ = (
        db.UniqueConstraint(
            "business_id",
            "name",
            name="uq_inventory_category_business_name",
        ),
    )
