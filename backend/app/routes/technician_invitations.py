from flask import Blueprint, request, jsonify, g, current_app
from flask_jwt_extended import jwt_required
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.middleware.auth_required import business_required
from app.services.technician_invitation_service import (
    create_invitation, list_invitations, accept_invitation, revoke_invitation
)

technician_invitations_bp = Blueprint(
    "technician_invitations", __name__, url_prefix="/api/v1/technician-invitations"
)


def _invitation_json(row):
    return {
        "id": str(row.id),
        "full_name": row.full_name,
        "email": row.email,
        "phone": row.phone,
        "skills": row.skills or [],
        "status": row.status,
        "expires_at": row.expires_at.isoformat(),
        "created_at": row.created_at.isoformat(),
        "accepted_at": row.accepted_at.isoformat() if row.accepted_at else None,
    }


def _auth_json(result):
    user, business, membership = result["user"], result["business"], result["membership"]
    return {
        "success": True,
        "message": "Technician account activated successfully",
        "data": {
            "user": {"id": str(user.id), "full_name": user.full_name, "email": user.email, "phone": user.phone},
            "business": {"id": str(business.id), "business_name": business.business_name,
                         "business_type": business.business_type, "preferred_language": business.preferred_language},
            "role": membership.role,
            "tokens": result["tokens"],
        },
    }


@technician_invitations_bp.route("", methods=["GET"])
@business_required(allowed_roles=["owner", "manager"])
def get_invitations():
    try:
        rows = list_invitations(g.current_business)
        return jsonify({"success": True, "data": [_invitation_json(row) for row in rows]}), 200
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Unable to list technician invitations")
        return jsonify({"success": False, "message": "Unable to load invitations"}), 500


@technician_invitations_bp.route("", methods=["POST"])
@business_required(allowed_roles=["owner", "manager"])
def send_invitation():
    data = request.get_json(silent=True) or {}
    try:
        invitation, delivery = create_invitation(g.current_business, g.current_user, data)
        message = "Technician invitation email sent successfully"
        return jsonify({"success": True, "message": message, "data": _invitation_json(invitation), "delivery": delivery}), 201
    except ValueError as error:
        db.session.rollback()
        return jsonify({"success": False, "message": str(error)}), 400
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Unable to create technician invitation")
        return jsonify({"success": False, "message": "Unable to create invitation"}), 500


@technician_invitations_bp.route("/<uuid:invitation_id>", methods=["DELETE"])
@business_required(allowed_roles=["owner", "manager"])
def cancel_invitation(invitation_id):
    try:
        row = revoke_invitation(g.current_business, invitation_id)
        return jsonify({"success": True, "message": "Invitation revoked", "data": _invitation_json(row)}), 200
    except LookupError as error:
        return jsonify({"success": False, "message": str(error)}), 404
    except ValueError as error:
        return jsonify({"success": False, "message": str(error)}), 400
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Unable to revoke technician invitation")
        return jsonify({"success": False, "message": "Unable to revoke invitation"}), 500


@technician_invitations_bp.route("/accept", methods=["POST"])
def accept():
    data = request.get_json(silent=True) or {}
    try:
        result = accept_invitation(data.get("token"), data.get("password"))
        return jsonify(_auth_json(result)), 200
    except ValueError as error:
        db.session.rollback()
        return jsonify({"success": False, "message": str(error)}), 400
    except IntegrityError:
        db.session.rollback()
        return jsonify({"success": False, "message": "The account details conflict with an existing account"}), 409
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Unable to accept technician invitation")
        return jsonify({"success": False, "message": "Unable to activate technician account"}), 500
