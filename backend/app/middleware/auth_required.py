
from functools import wraps

from flask import jsonify, g

from flask_jwt_extended import (
    jwt_required,
    get_jwt,
    get_jwt_identity
)

from app.extensions import db

from app.models import (
    User,
    Business,
    BusinessMember
)
import uuid

def business_required(allowed_roles=None):

    def decorator(function):

        @wraps(function)
        @jwt_required()
        def wrapper(*args, **kwargs):

            claims = get_jwt()

            user_id = get_jwt_identity()

            business_id = claims.get("business_id")

            if not business_id:
                return jsonify({
                    "success": False,
                    "message": "Business context missing"
                }), 403

            user = db.session.get(User, uuid.UUID(user_id))

            if not user or not user.is_active:
                return jsonify({
                    "success": False,
                    "message": "User account unavailable"
                }), 403

            business = db.session.get(
                Business,
                uuid.UUID(business_id)
            )

            if not business or not business.is_active:
                return jsonify({
                    "success": False,
                    "message": "Business unavailable"
                }), 403

            membership = BusinessMember.query.filter_by(
                user_id=user.id,
                business_id=business.id,
                is_active=True
            ).first()

            if not membership:
                return jsonify({
                    "success": False,
                    "message": "Business access denied"
                }), 403

            if (
                allowed_roles is not None
                and membership.role not in allowed_roles
            ):
                return jsonify({
                    "success": False,
                    "message": "Insufficient permissions"
                }), 403

            g.current_user = user
            g.current_business = business
            g.current_membership = membership

            return function(*args, **kwargs)

        return wrapper

    return decorator
