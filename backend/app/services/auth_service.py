from sqlalchemy import or_
from flask_jwt_extended import (
    create_access_token,
    create_refresh_token
)

from app.extensions import db

from app.models import (
    User,
    Business,
    BusinessMember
)

from app.utils.security import (
    hash_password,
    verify_password,
    normalize_email,
    normalize_phone,
    validate_password
)


def create_token_pair(user, business, membership):

    claims = {
        "business_id": str(business.id),
        "role": membership.role
    }

    access_token = create_access_token(
        identity=str(user.id),
        additional_claims=claims
    )

    refresh_token = create_refresh_token(
        identity=str(user.id),
        additional_claims=claims
    )

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "Bearer"
    }



def register_owner(data):

    # 1. Read and validate basic details
    full_name = data.get("full_name", "").strip()

    business_name = data.get(
        "business_name", ""
    ).strip()

    password = data.get("password", "")

    if not full_name or not business_name:
        raise ValueError(
            "Full name and business name are required"
        )

    # 2. Normalize contact details
    email = normalize_email(data.get("email"))

    phone = normalize_phone(data.get("phone"))

    business_phone = normalize_phone(
        data.get("business_phone")
    )

    # 3. Validate contact details
    if not email and not phone:
        raise ValueError(
            "Provide an email address or phone number"
        )

    if not business_phone:
        raise ValueError(
            "Business phone number is required"
        )

    # 4. Validate password
    if not validate_password(password):
        raise ValueError(
            "Password must be at least 10 characters "
            "and contain uppercase, lowercase and number"
        )

    # 5. Check duplicate email and phone
    conditions = []

    if email:
        conditions.append(User.email == email)

    if phone:
        conditions.append(User.phone == phone)

    if conditions and User.query.filter(
        or_(*conditions)
    ).first():

        raise ValueError(
            "Email or phone number is already registered"
        )

    # 6. Prepare user record
    user = User(
        full_name=full_name,
        email=email,
        phone=phone,
        password_hash=hash_password(password)
    )

    # 7. Prepare business record
    business = Business(
        business_name=business_name,
        business_type=data.get(
            "business_type", "repair"
        ),
        phone=business_phone,
        email=email,
        address=data.get("address"),
        preferred_language=data.get(
            "preferred_language", "te"
        ),
        timezone="Asia/Kolkata"
    )

    try:

        # 8. Insert user and business
        db.session.add(user)
        db.session.add(business)

        db.session.flush()

        # 9. Create owner membership
        membership = BusinessMember(
            user_id=user.id,
            business_id=business.id,
            role="owner",
            is_active=True
        )

        db.session.add(membership)

        db.session.flush()

        # 10. Generate authentication tokens
        tokens = create_token_pair(
            user,
            business,
            membership
        )

        # 11. Commit transaction
        db.session.commit()

        return {
            "user": user,
            "business": business,
            "membership": membership,
            "tokens": tokens
        }

    except Exception:

        db.session.rollback()

        raise


def authenticate_user(identifier, password):

    identifier = identifier.strip()

    if "@" in identifier:

        normalized = normalize_email(identifier)

        user = User.query.filter_by(
            email=normalized
        ).first()

    else:

        try:
            normalized = normalize_phone(identifier)
        except ValueError:
            normalized = None

        user = User.query.filter_by(
            phone=normalized
        ).first() if normalized else None

    if not user or not verify_password(
        user.password_hash,
        password
    ):
        raise ValueError("Invalid login credentials")

    if not user.is_active:
        raise ValueError("Account is inactive")

    membership = BusinessMember.query.filter_by(
        user_id=user.id,
        is_active=True
    ).first()

    if not membership:
        raise ValueError("No active business membership")

    business = db.session.get(
        Business,
        membership.business_id
    )

    if not business or not business.is_active:
        raise ValueError("Business account is inactive")

    tokens = create_token_pair(
        user,
        business,
        membership
    )

    return {
        "user": user,
        "business": business,
        "membership": membership,
        "tokens": tokens
    }
