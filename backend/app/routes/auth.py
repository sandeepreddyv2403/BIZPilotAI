import uuid
from datetime import datetime, timezone

from flask import Blueprint, request, jsonify, g

from flask_jwt_extended import (
    jwt_required,
    get_jwt,
    get_jwt_identity,
    decode_token
)

from app.extensions import db

from app.models import TokenBlocklist

from app.services.auth_service import (
    authenticate_user,
    create_token_pair
)
from app.services.email_verification_service import (
    start_owner_registration,
    resend_owner_registration_otp,
    verify_owner_registration_otp,
)

from app.middleware.auth_required import business_required


auth_bp = Blueprint("auth", __name__)


def serialize_auth_result(result):

    user = result["user"]
    business = result["business"]
    membership = result["membership"]

    return {
        "success": True,
        "message": "Authentication successful",
        "data": {
            "user": {
                "id": str(user.id),
                "full_name": user.full_name,
                "email": user.email,
                "phone": user.phone
            },
            "business": {
                "id": str(business.id),
                "business_name": business.business_name,
                "business_type": business.business_type,
                "preferred_language": business.preferred_language
            },
            "role": membership.role,
            "tokens": result["tokens"]
        }
    }


def revoke_token(token_data):

    jti = token_data.get("jti")

    if not jti:
        return

    existing = db.session.get(
        TokenBlocklist,
        jti
    )

    if existing:
        return

    expires_at = datetime.fromtimestamp(
        token_data["exp"],
        tz=timezone.utc
    )

    db.session.add(
        TokenBlocklist(
            jti=jti,
            user_id=uuid.UUID(get_jwt_identity()),
            expires_at=expires_at
        )
    )


@auth_bp.route("/register", methods=["POST"])
def register():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"success": False, "message": "Valid JSON body required"}), 400
    try:
        result = start_owner_registration(data)
        return jsonify({
            "success": True,
            "message": "Verification code sent to your email address",
            "data": result,
        }), 202
    except ValueError as error:
        db.session.rollback()
        return jsonify({"success": False, "message": str(error)}), 400
    except Exception:
        db.session.rollback()
        from flask import current_app
        current_app.logger.exception("Unable to start owner registration email verification")
        return jsonify({
            "success": False,
            "message": "Unable to send verification email. Check SMTP configuration and try again.",
        }), 503


@auth_bp.route("/register/verify-email", methods=["POST"])
def verify_registration_email():
    data = request.get_json(silent=True) or {}
    try:
        result = verify_owner_registration_otp(
            data.get("email"), data.get("otp")
        )
        return jsonify(serialize_auth_result(result)), 201
    except ValueError as error:
        db.session.rollback()
        return jsonify({"success": False, "message": str(error)}), 400
    except Exception:
        db.session.rollback()
        from flask import current_app
        current_app.logger.exception("Owner email verification failed")
        return jsonify({"success": False, "message": "Unable to verify email registration"}), 500


@auth_bp.route("/register/resend-otp", methods=["POST"])
def resend_registration_otp():
    data = request.get_json(silent=True) or {}
    try:
        result = resend_owner_registration_otp(data.get("email"))
        return jsonify({
            "success": True,
            "message": "A new verification code has been sent",
            "data": result,
        }), 200
    except ValueError as error:
        db.session.rollback()
        return jsonify({"success": False, "message": str(error)}), 400
    except Exception:
        db.session.rollback()
        from flask import current_app
        current_app.logger.exception("Unable to resend owner registration OTP")
        return jsonify({"success": False, "message": "Unable to resend verification email"}), 503


@auth_bp.route("/login", methods=["POST"])
def login():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "message": "Valid JSON body required"
        }), 400

    identifier = data.get("identifier", "")
    password = data.get("password", "")

    if not isinstance(identifier, str) or not isinstance(password, str):
        return jsonify({
            "success": False,
            "message": "Identifier and password are required"
        }), 400

    if not identifier.strip() or not password:
        return jsonify({
            "success": False,
            "message": "Identifier and password are required"
        }), 400

    try:

        result = authenticate_user(
            identifier,
            password
        )

        return jsonify(
            serialize_auth_result(result)
        ), 200

    except ValueError:

        return jsonify({
            "success": False,
            "message": "Invalid login credentials or unavailable account"
        }), 401



@auth_bp.route("/refresh", methods=["POST"])
@jwt_required(refresh=True)
def refresh():

    old_token = get_jwt()

    identity = get_jwt_identity()

    try:

        result = authenticate_user_from_refresh(
            identity,
            old_token
        )

        revoke_token(old_token)

        db.session.commit()

        return jsonify({
            "success": True,
            "data": result
        }), 200

    except ValueError:

        db.session.rollback()

        return jsonify({
            "success": False,
            "message": "Account or business access is unavailable"
        }), 403

    except Exception:

        db.session.rollback()

        return jsonify({
            "success": False,
            "message": "Unable to refresh session"
        }), 500



def authenticate_user_from_refresh(identity, claims):

    from app.models import User, Business, BusinessMember

    user = db.session.get(User, uuid.UUID(identity))

    if not user or not user.is_active:
        raise ValueError("Inactive user")

    business_id = claims.get("business_id")

    membership = BusinessMember.query.filter_by(
        user_id=user.id,
        business_id=business_id,
        is_active=True
    ).first()

    if not membership:
        raise ValueError("Inactive membership")

    business = db.session.get(
        Business,
        membership.business_id
    )

    if not business or not business.is_active:
        raise ValueError("Inactive business")

    return create_token_pair(
        user,
        business,
        membership
    )


@auth_bp.route("/logout", methods=["POST"])
@jwt_required()
def logout():

    access_claims = get_jwt()

    try:

        revoke_token(access_claims)

        data = request.get_json(silent=True) or {}

        refresh_token = data.get("refresh_token")

        if refresh_token:

            decoded = decode_token(refresh_token)

            if (
                decoded.get("type") != "refresh"
                or decoded.get("sub") != get_jwt_identity()
            ):
                return jsonify({
                    "success": False,
                    "message": "Invalid refresh token"
                }), 400

            revoke_token(decoded)

        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Logged out successfully"
        }), 200

    except Exception:

        db.session.rollback()

        return jsonify({
            "success": False,
            "message": "Logout failed"
        }), 400


@auth_bp.route("/me", methods=["GET"])
@business_required()
def me():

    user = g.current_user
    business = g.current_business
    membership = g.current_membership

    return jsonify({
        "success": True,
        "data": {
            "user": {
                "id": str(user.id),
                "full_name": user.full_name,
                "email": user.email,
                "phone": user.phone
            },
            "business": {
                "id": str(business.id),
                "business_name": business.business_name,
                "business_type": business.business_type
            },
            "role": membership.role
        }
    }), 200
