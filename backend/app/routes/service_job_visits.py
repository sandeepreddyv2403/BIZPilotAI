
from flask import Blueprint, current_app, g, jsonify, request

from app.extensions import db
from app.middleware.auth_required import business_required
from app.services.service_job_visit_service import (
    schedule_on_site_visit,
)


service_job_visits_bp = Blueprint(
    "service_job_visits",
    __name__,
    url_prefix="/api/v1/service-jobs",
)


@service_job_visits_bp.route(
    "/<job_id>/visit",
    methods=["PATCH"],
)
@business_required(allowed_roles=["owner", "manager"])
def schedule_service_job_visit(job_id):
    try:
        data = request.get_json(silent=True)

        if not isinstance(data, dict):
            return jsonify({
                "success": False,
                "error": "Request body must be a JSON object",
            }), 400

        job = schedule_on_site_visit(
            g.current_business,
            job_id,
            data,
        )

        return jsonify({
            "success": True,
            "message": "On-site visit scheduled successfully",
            "job": job,
        }), 200

    except LookupError as error:
        db.session.rollback()

        return jsonify({
            "success": False,
            "error": str(error),
        }), 404

    except ValueError as error:
        db.session.rollback()

        return jsonify({
            "success": False,
            "error": str(error),
        }), 400

    except Exception:
        db.session.rollback()

        current_app.logger.exception(
            "Failed to schedule on-site service visit"
        )

        return jsonify({
            "success": False,
            "error": "Unable to schedule service visit",
        }), 500
