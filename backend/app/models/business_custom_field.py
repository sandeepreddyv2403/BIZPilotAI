
import uuid

from datetime import datetime, timezone

from app.extensions import db


CUSTOM_FIELD_TYPES = {
    "text",
    "number",
    "dropdown",
    "multi_select",
    "checkbox",
    "date",
    "textarea",
}


class BusinessCustomFieldDefinition(db.Model):

    __tablename__ = "business_custom_field_definitions"

    id = db.Column(
        db.Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )

    business_id = db.Column(
        db.Uuid,
        db.ForeignKey("businesses.id"),
        nullable=False,
        index=True,
    )

    category_id = db.Column(
        db.Uuid,
        db.ForeignKey("business_service_categories.id"),
        nullable=True,
        index=True,
    )

    field_key = db.Column(
        db.String(80),
        nullable=False,
    )

    field_label = db.Column(
        db.String(120),
        nullable=False,
    )

    field_type = db.Column(
        db.String(30),
        nullable=False,
    )

    options = db.Column(
        db.JSON,
        nullable=False,
        default=list,
    )

    is_required = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
    )

    is_active = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
    )

    sort_order = db.Column(
        db.Integer,
        nullable=False,
        default=0,
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        db.UniqueConstraint(
            "business_id",
            "field_key",
            name="uq_custom_field_business_key",
        ),
        db.CheckConstraint(
            "field_type IN "
            "('text', 'number', 'dropdown', 'multi_select', "
            "'checkbox', 'date', 'textarea')",
            name="ck_custom_field_type",
        ),
    )
