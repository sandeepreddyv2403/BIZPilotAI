
from flask import Blueprint, current_app, g, jsonify, request

from app.middleware.auth_required import business_required
from app.services.business_settings_service import (
    get_business_service_settings,
    update_business_service_settings,
)


business_settings_bp = Blueprint(
    "business_settings",
    __name__,
    url_prefix="/api/v1/business",
)


@business_settings_bp.route(
    "/service-settings",
    methods=["GET"],
)
@business_required(allowed_roles=["owner", "manager"])
def get_service_settings():
    try:
        settings = get_business_service_settings(
            g.current_business
        )

        return jsonify({
            "success": True,
            "settings": settings,
        }), 200

    except Exception:
        current_app.logger.exception(
            "Failed to retrieve business service settings"
        )

        return jsonify({
            "success": False,
            "error": "Unable to retrieve service settings",
        }), 500


@business_settings_bp.route(
    "/service-settings",
    methods=["PATCH"],
)
@business_required(allowed_roles=["owner", "manager"])
def update_service_settings():
    try:
        data = request.get_json(silent=True)

        if not isinstance(data, dict):
            return jsonify({
                "success": False,
                "error": "Request body must be a JSON object",
            }), 400

        settings = update_business_service_settings(
            g.current_business,
            data,
        )

        return jsonify({
            "success": True,
            "message": "Business service settings updated successfully",
            "settings": settings,
        }), 200

    except ValueError as error:
        return jsonify({
            "success": False,
            "error": str(error),
        }), 400

    except Exception:
        from app.extensions import db

        db.session.rollback()

        current_app.logger.exception(
            "Failed to update business service settings"
        )

        return jsonify({
            "success": False,
            "error": "Unable to update service settings",
        }), 500
