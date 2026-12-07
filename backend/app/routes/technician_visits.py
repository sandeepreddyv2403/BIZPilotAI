
from flask import Blueprint, current_app, g, jsonify, request

from app.extensions import db
from app.middleware.auth_required import business_required
from app.services.technician_visit_service import (
    update_visit_status,
    get_visit_history,
)
from app.services.technician_visit_service import (
    update_visit_status,
    get_visit_history,
    update_technician_live_location,
    get_technician_live_location,
)

technician_visits_bp = Blueprint(
    "technician_visits",
    __name__,
    url_prefix="/api/v1",
)


@technician_visits_bp.route(
    "/technician/jobs/<job_id>/visit-status",
    methods=["PATCH"],
)
@business_required(allowed_roles=["technician"])
def update_technician_visit(job_id):
    try:
        data = request.get_json(silent=True)

        result = update_visit_status(
            g.current_business,
            g.current_user,
            job_id,
            data,
        )

        return jsonify({
            "success": True,
            "message": "Visit status updated successfully",
            "visit": result,
        }), 200

    except LookupError as error:
        db.session.rollback()
        return jsonify({
            "success": False,
            "error": str(error),
        }), 404

    except PermissionError as error:
        db.session.rollback()
        return jsonify({
            "success": False,
            "error": str(error),
        }), 403

    except ValueError as error:
        db.session.rollback()
        return jsonify({
            "success": False,
            "error": str(error),
        }), 400

    except Exception:
        db.session.rollback()
        current_app.logger.exception(
            "Technician visit status update failed"
        )

        return jsonify({
            "success": False,
            "error": "Unable to update visit status",
        }), 500


@technician_visits_bp.route(
    "/service-jobs/<job_id>/visit-history",
    methods=["GET"],
)
@business_required(
    allowed_roles=["owner", "manager", "technician"]
)
def service_job_visit_history(job_id):
    try:
        history = get_visit_history(
            g.current_business,
            job_id,
            g.current_user,
            g.current_membership.role,
        )

        return jsonify({
            "success": True,
            "history": history,
        }), 200

    except LookupError as error:
        return jsonify({
            "success": False,
            "error": str(error),
        }), 404

    except PermissionError as error:
        return jsonify({
            "success": False,
            "error": str(error),
        }), 403

    except ValueError as error:
        return jsonify({
            "success": False,
            "error": str(error),
        }), 400

    except Exception:
        current_app.logger.exception(
            "Failed to retrieve visit history"
        )

        return jsonify({
            "success": False,
            "error": "Unable to retrieve visit history",
        }), 500


@technician_visits_bp.route(
    "/technician/jobs/<job_id>/live-location",
    methods=["POST"],
)
@business_required(allowed_roles=["technician"])
def update_technician_location(job_id):
    try:
        result = update_technician_live_location(
            g.current_business,
            g.current_user,
            job_id,
            request.get_json(silent=True),
        )

        return jsonify({
            "success": True,
            "message": "Live location updated",
            "location": result,
        }), 200

    except LookupError as error:
        db.session.rollback()
        return jsonify({"success": False, "error": str(error)}), 404

    except PermissionError as error:
        db.session.rollback()
        return jsonify({"success": False, "error": str(error)}), 403

    except ValueError as error:
        db.session.rollback()
        return jsonify({"success": False, "error": str(error)}), 400

    except Exception:
        db.session.rollback()
        current_app.logger.exception("Live location update failed")
        return jsonify({
            "success": False,
            "error": "Unable to update live location",
        }), 500


@technician_visits_bp.route(
    "/service-jobs/<job_id>/live-location",
    methods=["GET"],
)
@business_required(
    allowed_roles=["owner", "manager", "technician"]
)
def service_job_live_location(job_id):
    try:
        result = get_technician_live_location(
            g.current_business,
            job_id,
            g.current_user,
            g.current_membership.role,
        )

        return jsonify({
            "success": True,
            "live_location": result,
        }), 200

    except LookupError as error:
        return jsonify({"success": False, "error": str(error)}), 404

    except PermissionError as error:
        return jsonify({"success": False, "error": str(error)}), 403

    except ValueError as error:
        return jsonify({"success": False, "error": str(error)}), 400

    except Exception:
        current_app.logger.exception("Live location retrieval failed")
        return jsonify({
            "success": False,
            "error": "Unable to retrieve live location",
        }), 500