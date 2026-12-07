
import uuid

from datetime import datetime, timezone

from app.extensions import db


class TechnicianSkill(db.Model):

    __tablename__ = "technician_skills"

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

    user_id = db.Column(
        db.Uuid,
        db.ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    skill_name = db.Column(
        db.String(100),
        nullable=False,
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        db.UniqueConstraint(
            "business_id",
            "user_id",
            "skill_name",
            name="uq_technician_business_skill",
        ),
    )
