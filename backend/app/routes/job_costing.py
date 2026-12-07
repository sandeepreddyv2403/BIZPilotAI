
import uuid

from flask import Blueprint, request, jsonify, g, current_app

from app.extensions import db
from app.middleware.auth_required import business_required

from app.services.job_costing_service import (
    list_job_costs,
    create_job_cost,
    update_job_cost,
    delete_job_cost,
)

from app.services.service_job_service import get_service_job


job_costing_bp = Blueprint("job_costing", __name__)


def error(message, status):
    return jsonify({
        "success": False,
        "message": message,
    }), status


def parse_id(value):
    try:
        return uuid.UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        return None


@job_costing_bp.route("/<job_id>/costs", methods=["GET"])
@business_required(allowed_roles=["owner", "manager", "technician"])
def get_costs(job_id):
    job_uuid = parse_id(job_id)

    if not job_uuid:
        return error("Invalid service job ID", 400)

    role = g.current_membership.role

    try:
        # Reuse the existing service-job access check.
        # This prevents technicians from viewing costs for
        # jobs that are not assigned to them, provided
        # get_service_job enforces technician assignment.
        job = get_service_job(
            job_id=job_uuid,
            business=g.current_business,
            user=g.current_user,
            role=role,
        )

        if not job:
            return error("Service job not found", 404)

        data = list_job_costs(
            job_uuid,
            g.current_business.id,
        )

        # Technicians receive expense entries only.
        # Do not expose revenue, profit, advance or balance data.
        if role == "technician":
            data = {
                "entries": data.get("entries", [])
            }

        return jsonify({
            "success": True,
            "data": data,
        }), 200

    except LookupError as exc:
        return error(str(exc), 404)

    except Exception:
        db.session.rollback()
        current_app.logger.exception(
            "Job costing retrieval failed"
        )
        return error("Unable to retrieve job costs", 500)


@job_costing_bp.route("/<job_id>/costs", methods=["POST"])
@business_required(allowed_roles=["owner", "manager"])
def add_cost(job_id):
    job_uuid = parse_id(job_id)
    data = request.get_json(silent=True)

    if not job_uuid:
        return error("Invalid service job ID", 400)

    if not isinstance(data, dict):
        return error("Valid JSON body required", 400)

    try:
        result = create_job_cost(
            job_uuid,
            g.current_business.id,
            g.current_user,
            data,
        )

        return jsonify({
            "success": True,
            "message": "Cost entry added",
            "data": result,
        }), 201

    except ValueError as exc:
        return error(str(exc), 400)

    except LookupError as exc:
        return error(str(exc), 404)

    except Exception:
        db.session.rollback()
        current_app.logger.exception(
            "Job cost creation failed"
        )
        return error("Unable to add job cost", 500)


@job_costing_bp.route(
    "/<job_id>/costs/<entry_id>",
    methods=["PATCH", "DELETE"],
)
@business_required(allowed_roles=["owner", "manager"])
def edit_or_delete_cost(job_id, entry_id):
    job_uuid = parse_id(job_id)
    entry_uuid = parse_id(entry_id)

    if not job_uuid or not entry_uuid:
        return error("Invalid job or cost entry ID", 400)

    try:
        if request.method == "DELETE":
            result = delete_job_cost(
                job_uuid,
                entry_uuid,
                g.current_business.id,
            )

            return jsonify({
                "success": True,
                "message": "Cost entry deleted",
                "data": result,
            }), 200

        data = request.get_json(silent=True)

        if not isinstance(data, dict):
            return error("Valid JSON body required", 400)

        result = update_job_cost(
            job_uuid,
            entry_uuid,
            g.current_business.id,
            g.current_user,
            data,
        )

        return jsonify({
            "success": True,
            "message": "Cost entry updated",
            "data": result,
        }), 200

    except ValueError as exc:
        return error(str(exc), 400)

    except LookupError as exc:
        return error(str(exc), 404)

    except Exception:
        db.session.rollback()
        current_app.logger.exception(
            "Job cost update failed"
        )
        return error("Unable to update job cost", 500)
