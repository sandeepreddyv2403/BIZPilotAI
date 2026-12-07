import uuid
from datetime import datetime, timezone

from app.extensions import db


class EmailVerification(db.Model):
    __tablename__ = "email_verifications"

    id = db.Column(db.Uuid, primary_key=True, default=uuid.uuid4)
    email = db.Column(db.String(150), nullable=False, unique=True, index=True)
    otp_hash = db.Column(db.String(128), nullable=False)
    otp_salt = db.Column(db.String(64), nullable=False)
    registration_data = db.Column(db.JSON, nullable=False)
    expires_at = db.Column(db.DateTime(timezone=True), nullable=False)
    resend_after = db.Column(db.DateTime(timezone=True), nullable=False)
    attempts = db.Column(db.Integer, nullable=False, default=0, server_default="0")
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )
