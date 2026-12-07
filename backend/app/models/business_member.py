
import uuid

from app.extensions import db


class BusinessMember(db.Model):

    __tablename__ = "business_members"

    id = db.Column(
        db.Uuid,
        primary_key=True,
        default=uuid.uuid4
    )

    business_id = db.Column(
        db.Uuid,
        db.ForeignKey("businesses.id"),
        nullable=False
    )

    user_id = db.Column(
        db.Uuid,
        db.ForeignKey("users.id"),
        nullable=False
    )

    role = db.Column(
        db.String(30),
        nullable=False
    )

    is_active = db.Column(
        db.Boolean,
        default=True,
        nullable=False
    )

    __table_args__ = (

        db.UniqueConstraint(
            "business_id",
            "user_id",
            name="uq_business_member"
        ),

        db.CheckConstraint(
            "role IN ('owner', 'manager', 'technician')",
            name="ck_business_member_role"
        ),

    )
