import uuid
from datetime import datetime, timezone
from app.extensions import db


class TechnicianInvitation(db.Model):
    __tablename__ = "technician_invitations"

    id = db.Column(db.Uuid, primary_key=True, default=uuid.uuid4)
    business_id = db.Column(db.Uuid, db.ForeignKey("businesses.id"), nullable=False, index=True)
    invited_by_user_id = db.Column(db.Uuid, db.ForeignKey("users.id"), nullable=False)
    email = db.Column(db.String(150), nullable=False, index=True)
    full_name = db.Column(db.String(150), nullable=False)
    phone = db.Column(db.String(20), nullable=True)
    skills = db.Column(db.JSON, nullable=False, default=list)
    token_hash = db.Column(db.String(64), nullable=False, unique=True, index=True)
    status = db.Column(db.String(20), nullable=False, default="pending", index=True)
    expires_at = db.Column(db.DateTime(timezone=True), nullable=False)
    accepted_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        db.CheckConstraint("status IN ('pending', 'accepted', 'revoked', 'expired')", name="ck_technician_invitation_status"),
    )
