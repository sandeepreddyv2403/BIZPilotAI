import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

from flask import current_app
from sqlalchemy import func

from app.extensions import db
from app.models import TechnicianInvitation, User, Business, BusinessMember, TechnicianSkill
from app.utils.security import normalize_email, normalize_phone, hash_password, validate_password
from app.services.auth_service import create_token_pair
from app.services.email_service import send_email


def _utcnow():
    return datetime.now(timezone.utc)


def _token_hash(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()



def _send_invitation_email(invitation, raw_token, business_name):
    cfg = current_app.config
    base_url = cfg["FRONTEND_BASE_URL"].rstrip("/")

    url = (
        f"{base_url}/technician/activate?"
        f"{urlencode({'token': raw_token})}"
    )

    email_body = (
        f"Hello {invitation.full_name},\n\n"
        f"You have been invited to join {business_name} "
        f"as a technician on BizPilot AI.\n\n"
        f"Open this secure link to accept the invitation:\n"
        f"{url}\n\n"
        f"This link expires in "
        f"{cfg['INVITATION_TOKEN_EXPIRES_HOURS']} hours "
        f"and can be used once.\n"
    )

    send_email(
        invitation.email,
        f"Join {business_name} on BizPilot AI",
        email_body,
    )

    return "sent"



def create_invitation(business, invited_by, data):
    full_name = (data.get("full_name") or "").strip()
    email = normalize_email(data.get("email"))
    phone = normalize_phone(data.get("phone")) if data.get("phone") else None
    skills = data.get("skills") or []
    if not full_name or not email:
        raise ValueError("Technician name and email are required")
    if not isinstance(skills, list) or any(not isinstance(x, str) or not x.strip() for x in skills):
        raise ValueError("Skills must be a list of non-empty names")

    existing_user = User.query.filter(func.lower(User.email) == email).first()
    if existing_user:
        membership = BusinessMember.query.filter_by(business_id=business.id, user_id=existing_user.id).first()
        if membership and membership.is_active:
            raise ValueError("This user already has active access to the business")
        if membership and membership.role != "technician":
            raise ValueError("This user already belongs to the business with another role")
    if phone:
        phone_owner = User.query.filter(User.phone == phone).first()
        if phone_owner and (not existing_user or phone_owner.id != existing_user.id):
            raise ValueError("This phone number is already registered to another account")

    pending = TechnicianInvitation.query.filter_by(
        business_id=business.id, email=email, status="pending"
    ).all()
    for old in pending:
        old.status = "revoked"

    raw_token = secrets.token_urlsafe(36)
    expiry = _utcnow() + timedelta(hours=current_app.config["INVITATION_TOKEN_EXPIRES_HOURS"])
    invitation = TechnicianInvitation(
        business_id=business.id,
        invited_by_user_id=invited_by.id,
        email=email,
        full_name=full_name,
        phone=phone,
        skills=[x.strip() for x in skills],
        token_hash=_token_hash(raw_token),
        status="pending",
        expires_at=expiry,
    )
    db.session.add(invitation)
    db.session.flush()
    delivery = _send_invitation_email(invitation, raw_token, business.business_name)
    db.session.commit()
    return invitation, delivery


def list_invitations(business):
    rows = TechnicianInvitation.query.filter_by(business_id=business.id).order_by(
        TechnicianInvitation.created_at.desc()
    ).all()
    now = _utcnow()
    for row in rows:
        if row.status == "pending" and row.expires_at <= now:
            row.status = "expired"
    db.session.commit()
    return rows


def accept_invitation(token, password=None):
    if not isinstance(token, str) or len(token) < 20:
        raise ValueError("Invalid or expired invitation link")
    invitation = TechnicianInvitation.query.filter_by(token_hash=_token_hash(token)).with_for_update().first()
    if not invitation or invitation.status != "pending":
        raise ValueError("This invitation is invalid, expired, or already used")
    if invitation.expires_at <= _utcnow():
        invitation.status = "expired"
        db.session.commit()
        raise ValueError("This invitation has expired. Ask the business owner to send a new one")

    user = User.query.filter(func.lower(User.email) == invitation.email).with_for_update().first()
    if user is None:
        if not validate_password(password):
            raise ValueError("Create a password with at least 10 characters, uppercase, lowercase and a number")
        user = User(
            full_name=invitation.full_name,
            email=invitation.email,
            phone=invitation.phone,
            password_hash=hash_password(password),
            is_active=True,
        )
        db.session.add(user)
        db.session.flush()
    else:
        if not user.is_active:
            if not validate_password(password):
                raise ValueError("Create a password with at least 10 characters, uppercase, lowercase and a number")
            user.password_hash = hash_password(password)
            user.is_active = True
        if invitation.phone and not user.phone:
            user.phone = invitation.phone

    membership = BusinessMember.query.filter_by(
        business_id=invitation.business_id, user_id=user.id
    ).with_for_update().first()
    if membership:
        if membership.role != "technician":
            raise ValueError("This account already has a different role in this business")
        if membership.is_active:
            raise ValueError("This account is already an active technician")
        membership.is_active = True
    else:
        membership = BusinessMember(
            business_id=invitation.business_id,
            user_id=user.id,
            role="technician",
            is_active=True,
        )
        db.session.add(membership)
        db.session.flush()

    for skill_name in invitation.skills or []:
        exists = TechnicianSkill.query.filter_by(
            business_id=invitation.business_id,
            user_id=user.id,
            skill_name=skill_name,
        ).first()
        if not exists:
            db.session.add(TechnicianSkill(
                business_id=invitation.business_id,
                user_id=user.id,
                skill_name=skill_name,
            ))

    invitation.status = "accepted"
    invitation.accepted_at = _utcnow()
    business = db.session.get(Business, invitation.business_id)
    tokens = create_token_pair(user, business, membership)
    db.session.commit()
    return {"user": user, "business": business, "membership": membership, "tokens": tokens}


def revoke_invitation(business, invitation_id):
    row = TechnicianInvitation.query.filter_by(id=invitation_id, business_id=business.id).first()
    if not row:
        raise LookupError("Invitation not found")
    if row.status != "pending":
        raise ValueError("Only pending invitations can be revoked")
    row.status = "revoked"
    db.session.commit()
    return row
