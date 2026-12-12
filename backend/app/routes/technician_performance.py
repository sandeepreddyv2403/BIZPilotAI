from flask import Blueprint, current_app, g, jsonify, request

from app.middleware.auth_required import business_required
from app.services.technician_performance_service import get_technician_performance

technician_performance_bp = Blueprint(
    "technician_performance",
    __name__,
    url_prefix="/api/v1/business-analytics",
)


@technician_performance_bp.route("/technician-performance", methods=["GET"])
@business_required(allowed_roles=["owner", "manager"])
def technician_performance():
    try:
        data = get_technician_performance(
            business=g.current_business,
            start_date=request.args.get("start_date"),
            end_date=request.args.get("end_date"),
        )
        return jsonify({"success": True, "data": data}), 200
    except ValueError as error:
        return jsonify({"success": False, "message": str(error)}), 400
    except Exception:
        current_app.logger.exception("Technician performance analytics failed")
        return jsonify({"success": False, "message": "Unable to load technician performance."}), 500
