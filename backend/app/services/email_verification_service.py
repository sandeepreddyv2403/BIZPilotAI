import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import or_

from app.extensions import db
from app.models import EmailVerification, User, Business, BusinessMember
from app.services.email_service import send_email
from app.services.auth_service import create_token_pair
from app.utils.security import (
    normalize_email, normalize_phone, hash_password, validate_password
)
from app.services.customer_communication_templates import (
    ensure_default_customer_templates,
)

OTP_TTL_MINUTES = 10
OTP_RESEND_SECONDS = 60
OTP_MAX_ATTEMPTS = 5


def _now():
    return datetime.now(timezone.utc)


def _otp_digest(salt, otp):
    return hashlib.sha256(f"{salt}:{otp}".encode("utf-8")).hexdigest()


def _validate_registration(data):
    full_name = (data.get("full_name") or "").strip()
    business_name = (data.get("business_name") or "").strip()
    email = normalize_email(data.get("email"))
    password = data.get("password") or ""
    if not full_name or not business_name:
        raise ValueError("Owner name and business name are required")
    if not email:
        raise ValueError("A valid email address is required for verification")
    if not validate_password(password):
        raise ValueError(
            "Password must be at least 10 characters and contain uppercase, lowercase and number"
        )
    phone = normalize_phone(data.get("phone")) if data.get("phone") else None
    business_phone = normalize_phone(data.get("business_phone"))
    if not business_phone:
        raise ValueError("Business phone number is required")
    if User.query.filter(
        or_(User.email == email, User.phone == phone) if phone
        else User.email == email
    ).first():
        raise ValueError("Email or phone number is already registered")
    return {
        "full_name": full_name,
        "email": email,
        "phone": phone,
        "password_hash": hash_password(password),
        "business_name": business_name,
        "business_phone": business_phone,
        "address": (data.get("address") or "").strip() or None,
        "business_type": data.get("business_type") or "repair",
        "preferred_language": data.get("preferred_language") or "te",
    }


def _send_otp(email, otp):
    send_email(
        email,
        "Verify your BizPilot AI email",
        (
            "Hello,\n\n"
            f"Your BizPilot AI registration verification code is: {otp}\n\n"
            f"This code expires in {OTP_TTL_MINUTES} minutes and can be used once. "
            f"You have {OTP_MAX_ATTEMPTS} attempts.\n\n"
            "If you did not request this registration, you can ignore this email.\n"
        ),
    )


def start_owner_registration(data):
    payload = _validate_registration(data)
    email = payload["email"]
    now = _now()
    row = EmailVerification.query.filter_by(email=email).with_for_update().first()
    if row and row.resend_after > now:
        wait = max(1, int((row.resend_after - now).total_seconds()))
        raise ValueError(f"Please wait {wait} seconds before requesting another code")

    otp = f"{secrets.randbelow(1_000_000):06d}"
    salt = secrets.token_hex(16)
    if row is None:
        row = EmailVerification(email=email)
        db.session.add(row)
    row.otp_salt = salt
    row.otp_hash = _otp_digest(salt, otp)
    row.registration_data = payload
    row.expires_at = now + timedelta(minutes=OTP_TTL_MINUTES)
    row.resend_after = now + timedelta(seconds=OTP_RESEND_SECONDS)
    row.attempts = 0
    # Never print OTPs or verification links to the terminal.
    _send_otp(email, otp)
    db.session.commit()
    return {"email": email, "expires_in_seconds": OTP_TTL_MINUTES * 60}


def resend_owner_registration_otp(email):
    email = normalize_email(email)
    row = EmailVerification.query.filter_by(email=email).with_for_update().first()
    if not row:
        raise ValueError("No pending registration was found for this email")
    now = _now()
    if row.resend_after > now:
        wait = max(1, int((row.resend_after - now).total_seconds()))
        raise ValueError(f"Please wait {wait} seconds before requesting another code")
    otp = f"{secrets.randbelow(1_000_000):06d}"
    salt = secrets.token_hex(16)
    row.otp_salt = salt
    row.otp_hash = _otp_digest(salt, otp)
    row.expires_at = now + timedelta(minutes=OTP_TTL_MINUTES)
    row.resend_after = now + timedelta(seconds=OTP_RESEND_SECONDS)
    row.attempts = 0
    _send_otp(email, otp)
    db.session.commit()
    return {"email": email, "expires_in_seconds": OTP_TTL_MINUTES * 60}


def verify_owner_registration_otp(email, otp):
    email = normalize_email(email)
    if not isinstance(otp, str) or not otp.isdigit() or len(otp) != 6:
        raise ValueError("Enter the 6-digit verification code")
    row = EmailVerification.query.filter_by(email=email).with_for_update().first()
    if not row:
        raise ValueError("No pending registration was found. Please register again")
    now = _now()
    expires = row.expires_at
    resend_after = row.resend_after
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if expires <= now:
        db.session.delete(row)
        db.session.commit()
        raise ValueError("Verification code expired. Please request a new code")
    if row.attempts >= OTP_MAX_ATTEMPTS:
        raise ValueError("Too many incorrect attempts. Request a new code")
    if not secrets.compare_digest(row.otp_hash, _otp_digest(row.otp_salt, otp)):
        row.attempts += 1
        db.session.commit()
        remaining = max(0, OTP_MAX_ATTEMPTS - row.attempts)
        raise ValueError(f"Incorrect verification code. {remaining} attempt(s) remaining")

    payload = dict(row.registration_data or {})
    if not payload:
        raise ValueError("Registration data is unavailable. Please register again")
    email = payload["email"]
    conditions = [User.email == email]
    if payload.get("phone"):
        conditions.append(User.phone == payload["phone"])
    if User.query.filter(or_(*conditions)).first():
        raise ValueError("Email or phone number is already registered")

    user = User(
        full_name=payload["full_name"],
        email=email,
        phone=payload.get("phone"),
        password_hash=payload["password_hash"],
        is_active=True,
    )
    business = Business(
        business_name=payload["business_name"],
        business_type=payload["business_type"],
        phone=payload["business_phone"],
        email=email,
        address=payload.get("address"),
        preferred_language=payload["preferred_language"],
        timezone="Asia/Kolkata",
    )
    db.session.add(user)
    db.session.add(business)
    db.session.flush()
    membership = BusinessMember(
        user_id=user.id, business_id=business.id,
        role="owner", is_active=True
    )
    db.session.add(membership)
    db.session.flush()

    ensure_default_customer_templates(
        business_id=business.id,
        created_by=user.id,
    )

    tokens = create_token_pair(user, business, membership)
    db.session.delete(row)
    db.session.commit()
    return {
        "user": user, "business": business,
        "membership": membership, "tokens": tokens
    }
