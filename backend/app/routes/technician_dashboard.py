
from flask import Blueprint, jsonify, g, current_app

from app.middleware.auth_required import business_required
from app.services.technician_dashboard_service import (
    get_technician_dashboard,
)

technician_dashboard_bp = Blueprint(
    "technician_dashboard",
    __name__,
    url_prefix="/api/v1/technician",
)


@technician_dashboard_bp.route("/dashboard", methods=["GET"])
@business_required(allowed_roles=["technician"])
def technician_dashboard():
    try:
        dashboard = get_technician_dashboard(
            business=g.current_business,
            user=g.current_user,
        )

        return jsonify({
            "success": True,
            "data": dashboard,
        }), 200

    except Exception:
        current_app.logger.exception(
            "Technician dashboard retrieval failed"
        )

        return jsonify({
            "success": False,
            "message": "Unable to retrieve technician dashboard",
        }), 500
