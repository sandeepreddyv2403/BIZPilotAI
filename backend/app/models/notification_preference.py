import uuid
from datetime import datetime, timezone

from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc)


class NotificationPreference(db.Model):
    __tablename__ = "notification_preferences"

    id = db.Column(db.Uuid, primary_key=True, default=uuid.uuid4)
    business_id = db.Column(db.Uuid, db.ForeignKey("businesses.id"), nullable=False, index=True)
    user_id = db.Column(db.Uuid, db.ForeignKey("users.id"), nullable=False, index=True)

    push_jobs = db.Column(db.Boolean, nullable=False, default=True)
    push_expenses = db.Column(db.Boolean, nullable=False, default=True)
    push_inventory = db.Column(db.Boolean, nullable=False, default=True)
    push_reminders = db.Column(db.Boolean, nullable=False, default=True)
    push_general = db.Column(db.Boolean, nullable=False, default=True)

    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    __table_args__ = (
        db.UniqueConstraint("business_id", "user_id", name="uq_notification_preference_business_user"),
    )


class ExpoPushToken(db.Model):
    __tablename__ = "expo_push_tokens"

    id = db.Column(db.Uuid, primary_key=True, default=uuid.uuid4)
    business_id = db.Column(db.Uuid, db.ForeignKey("businesses.id"), nullable=False, index=True)
    user_id = db.Column(db.Uuid, db.ForeignKey("users.id"), nullable=False, index=True)
    expo_push_token = db.Column(db.String(255), nullable=False, unique=True)
    device_id = db.Column(db.String(180), nullable=True)
    platform = db.Column(db.String(20), nullable=False, default="unknown")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    __table_args__ = (
        db.UniqueConstraint("business_id", "user_id", "device_id", name="uq_expo_token_business_user_device"),
        db.CheckConstraint("platform IN ('ios', 'android', 'web', 'unknown')", name="ck_expo_push_token_platform"),
    )
