
import uuid

from datetime import datetime, timezone

from app.extensions import db


class User(db.Model):

    __tablename__ = "users"

    id = db.Column(
        db.Uuid,
        primary_key=True,
        default=uuid.uuid4
    )

    full_name = db.Column(
        db.String(150),
        nullable=False
    )

    email = db.Column(
        db.String(150),
        unique=True,
        nullable=True,
        index=True
    )

    phone = db.Column(
        db.String(20),
        unique=True,
        nullable=True,
        index=True
    )

    password_hash = db.Column(
        db.Text,
        nullable=False
    )

    is_active = db.Column(
        db.Boolean,
        default=True,
        nullable=False
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    __table_args__ = (
        db.CheckConstraint(
            "email IS NOT NULL OR phone IS NOT NULL",
            name="ck_user_contact_required"
        ),
    )
