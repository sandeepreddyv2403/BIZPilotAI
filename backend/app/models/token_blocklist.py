
from datetime import datetime, timezone

from app.extensions import db


class TokenBlocklist(db.Model):

    __tablename__ = "token_blocklist"

    jti = db.Column(
        db.String(36),
        primary_key=True
    )

    user_id = db.Column(
        db.Uuid,
        db.ForeignKey("users.id"),
        nullable=False,
        index=True
    )

    expires_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )
