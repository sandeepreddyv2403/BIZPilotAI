
from flask import Blueprint, jsonify, g

from app.extensions import db
from app.middleware.auth_required import business_required

from app.services.inventory_dashboard_service import (
    get_inventory_dashboard,
    get_low_stock_alerts,
)


inventory_dashboard_bp = Blueprint(
    "inventory_dashboard",
    __name__
)


def error_response(message, status):
    return jsonify({
        "success": False,
        "message": message
    }), status


@inventory_dashboard_bp.route(
    "/dashboard",
    methods=["GET"]
)
@business_required(allowed_roles=["owner", "manager"])
def inventory_dashboard():

    try:
        result = get_inventory_dashboard(
            g.current_business
        )

        return jsonify({
            "success": True,
            "data": result
        }), 200

    except Exception:
        db.session.rollback()

        inventory_dashboard_bp.logger.exception(
            "Inventory dashboard loading failed"
        )

        return error_response(
            "Unable to load inventory dashboard",
            500
        )


@inventory_dashboard_bp.route(
    "/alerts/low-stock",
    methods=["GET"]
)
@business_required(allowed_roles=["owner", "manager"])
def low_stock_alerts():

    try:
        alerts = get_low_stock_alerts(
            g.current_business
        )

        return jsonify({
            "success": True,
            "data": {
                "total_alerts": len(alerts),
                "alerts": alerts,
            }
        }), 200

    except Exception:
        db.session.rollback()

        inventory_dashboard_bp.logger.exception(
            "Low-stock alerts loading failed"
        )

        return error_response(
            "Unable to retrieve inventory alerts",
            500
        )


@inventory_dashboard_bp.route("/analytics", methods=["GET"])
@business_required(allowed_roles=["owner", "manager"])
def inventory_analytics():
    """Read-only inventory movement and purchase analytics."""
    from app.services.inventory_analytics_service import get_inventory_analytics
    from flask import request

    try:
        result = get_inventory_analytics(
            g.current_business.id,
            request.args.get("start_date"),
            request.args.get("end_date"),
        )
        return jsonify({"success": True, "data": result}), 200
    except ValueError as exc:
        return error_response(str(exc), 400)
    except Exception:
        db.session.rollback()
        inventory_dashboard_bp.logger.exception("Inventory analytics loading failed")
        return error_response("Unable to load inventory analytics", 500)
