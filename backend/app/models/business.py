
import uuid

from datetime import datetime, timezone

from app.extensions import db


class Business(db.Model):

    __tablename__ = "businesses"

    id = db.Column(
        db.Uuid,
        primary_key=True,
        default=uuid.uuid4
    )

    business_name = db.Column(
        db.String(150),
        nullable=False
    )

    business_type = db.Column(
        db.String(50),
        nullable=False,
        default="repair"
    )

    phone = db.Column(
        db.String(20),
        nullable=False
    )

    email = db.Column(
        db.String(150),
        nullable=True
    )

    address = db.Column(
        db.Text,
        nullable=True
    )

    preferred_language = db.Column(
        db.String(10),
        default="te",
        nullable=False
    )

    timezone = db.Column(
        db.String(50),
        default="Asia/Kolkata",
        nullable=False
    )

    is_active = db.Column(
        db.Boolean,
        default=True,
        nullable=False
    )

    supports_workshop = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
    )

    supports_on_site = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
    )

    service_configuration = db.Column(
        db.JSON,
        nullable=False,
        default=dict,
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )
