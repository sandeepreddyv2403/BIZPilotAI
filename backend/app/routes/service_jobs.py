
import uuid

from flask import Blueprint, request, jsonify, g, current_app
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.middleware.auth_required import business_required

from app.services.service_job_service import (
    create_service_job,
    get_service_jobs,
    get_service_job,
    update_service_job,
    get_job_history,
    serialize_job,
    get_business_sla_policies,
    update_business_sla_policies,
    get_sla_summary,
)


service_jobs_bp = Blueprint(
    "service_jobs",
    __name__,
)


def parse_job_id(value):
    try:
        return uuid.UUID(value)
    except (ValueError, TypeError, AttributeError):
        return None


def error_response(message, status):
    return jsonify({
        "success": False,
        "message": message,
    }), status


@service_jobs_bp.route("", methods=["POST"])
@business_required(allowed_roles=["owner", "manager"])
def add_service_job():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return error_response("Valid JSON body required", 400)

    try:
        job = create_service_job(
            data=data,
            business=g.current_business,
            user=g.current_user,
        )

        return jsonify({
            "success": True,
            "message": "Service job created successfully",
            "data": serialize_job(job),
        }), 201

    except ValueError as error:
        return error_response(str(error), 400)

    except IntegrityError:
        db.session.rollback()
        current_app.logger.exception(
            "Service job creation conflict"
        )
        return error_response(
            "Unable to create job due to a data conflict. Please retry.",
            409,
        )

    except Exception:
        db.session.rollback()
        current_app.logger.exception(
            "Service job creation failed"
        )
        return error_response(
            "Unable to create service job",
            500,
        )



@service_jobs_bp.route("", methods=["GET"])
@business_required(
    allowed_roles=["owner", "manager", "technician"]
)
def list_service_jobs():
    try:
        # Validate pagination parameters
        try:
            page = int(request.args.get("page", "1"))
            per_page = int(request.args.get("per_page", "10"))
        except (ValueError, TypeError):
            return error_response(
                "Pagination values must be integers",
                400,
            )

        if page < 1 or per_page < 1 or per_page > 100:
            return error_response(
                "Invalid pagination values",
                400,
            )

        # Retrieve jobs for the authenticated business
        result = get_service_jobs(
            business=g.current_business,
            user=g.current_user,
            role=g.current_membership.role,
            search=request.args.get("search", ""),
            status=request.args.get("status", "all"),
            priority=request.args.get("priority", "all"),
            page=page,
            per_page=per_page,
        )

        return jsonify({
            "success": True,
            "data": result,
        }), 200

    except ValueError as error:
        return error_response(str(error), 400)

    except Exception:
        db.session.rollback()
        current_app.logger.exception(
            "Service job listing failed"
        )
        return error_response(
            "Unable to retrieve service jobs",
            500,
        )



@service_jobs_bp.route("/<job_id>", methods=["GET"])
@business_required(
    allowed_roles=["owner", "manager", "technician"]
)
def service_job_details(job_id):
    job_uuid = parse_job_id(job_id)

    if not job_uuid:
        return error_response("Invalid service job ID", 400)

    job = get_service_job(
        job_id=job_uuid,
        business=g.current_business,
        user=g.current_user,
        role=g.current_membership.role,
    )

    if not job:
        return error_response("Service job not found", 404)

    return jsonify({
        "success": True,
        "data": serialize_job(job),
    }), 200


@service_jobs_bp.route("/<job_id>", methods=["PATCH"])
@business_required(
    allowed_roles=["owner", "manager", "technician"]
)
def edit_service_job(job_id):
    job_uuid = parse_job_id(job_id)

    if not job_uuid:
        return error_response("Invalid service job ID", 400)

    job = get_service_job(
        job_id=job_uuid,
        business=g.current_business,
        user=g.current_user,
        role=g.current_membership.role,
    )

    if not job:
        return error_response("Service job not found", 404)

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return error_response("Valid JSON body required", 400)

    try:
        updated_job = update_service_job(
            job=job,
            data=data,
            business=g.current_business,
            user=g.current_user,
            role=g.current_membership.role,
        )

        return jsonify({
            "success": True,
            "message": "Service job updated successfully",
            "data": serialize_job(updated_job),
        }), 200

    except ValueError as error:
        db.session.rollback()
        return error_response(str(error), 400)

    except IntegrityError:
        db.session.rollback()
        current_app.logger.exception(
            "Service job update conflict"
        )
        return error_response(
            "Unable to update job due to a data conflict",
            409,
        )

    except Exception:
        db.session.rollback()
        current_app.logger.exception(
            "Service job update failed"
        )
        return error_response(
            "Unable to update service job",
            500,
        )


@service_jobs_bp.route(
    "/<job_id>/history",
    methods=["GET"],
)
@business_required(
    allowed_roles=["owner", "manager", "technician"]
)
def service_job_history(job_id):
    job_uuid = parse_job_id(job_id)

    if not job_uuid:
        return error_response("Invalid service job ID", 400)

    job = get_service_job(
        job_id=job_uuid,
        business=g.current_business,
        user=g.current_user,
        role=g.current_membership.role,
    )

    if not job:
        return error_response("Service job not found", 404)

    return jsonify({
        "success": True,
        "data": get_job_history(
            job=job,
            business=g.current_business,
        ),
    }), 200


@service_jobs_bp.route("/sla-policies", methods=["GET"])
@business_required(allowed_roles=["owner", "manager"])
def list_sla_policies():
    return jsonify({
        "success": True,
        "data": get_business_sla_policies(g.current_business),
    }), 200


@service_jobs_bp.route("/sla-policies", methods=["PUT"])
@business_required(allowed_roles=["owner", "manager"])
def save_sla_policies():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error_response("Valid JSON body required", 400)
    try:
        policies = update_business_sla_policies(
            g.current_business, data.get("policies")
        )
        return jsonify({
            "success": True,
            "message": "SLA policies updated successfully",
            "data": policies,
        }), 200
    except ValueError as error:
        db.session.rollback()
        return error_response(str(error), 400)
    except Exception:
        db.session.rollback()
        current_app.logger.exception("SLA policy update failed")
        return error_response("Unable to update SLA policies", 500)


@service_jobs_bp.route("/sla-summary", methods=["GET"])
@business_required(allowed_roles=["owner", "manager"])
def service_job_sla_summary():
    return jsonify({
        "success": True,
        "data": get_sla_summary(g.current_business),
    }), 200
