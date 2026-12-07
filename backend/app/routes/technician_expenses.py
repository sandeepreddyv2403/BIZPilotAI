import uuid
from flask import Blueprint, request, jsonify, g, current_app

from app.extensions import db
from app.middleware.auth_required import business_required
from app.services.technician_expense_service import (
    submit_expense, list_my_submissions, list_business_submissions, review_submission,
)

technician_expenses_bp = Blueprint("technician_expenses", __name__)


def _error(message, status):
    return jsonify({"success": False, "message": message}), status


def _uuid(value):
    try:
        return uuid.UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        return None


@technician_expenses_bp.route("/jobs/<job_id>", methods=["POST"])
@business_required(allowed_roles=["technician"])
def create_submission(job_id):
    job_uuid = _uuid(job_id)
    data = request.get_json(silent=True)
    if not job_uuid:
        return _error("Invalid service job ID", 400)
    if not isinstance(data, dict):
        return _error("Valid JSON body required", 400)
    try:
        result = submit_expense(job_uuid, g.current_business, g.current_user, data)
        return jsonify({"success": True, "message": "Expense submitted for approval", "data": result}), 201
    except ValueError as exc:
        db.session.rollback()
        return _error(str(exc), 400)
    except LookupError as exc:
        db.session.rollback()
        return _error(str(exc), 404)
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Technician expense submission failed")
        return _error("Unable to submit expense", 500)


@technician_expenses_bp.route("/mine", methods=["GET"])
@business_required(allowed_roles=["technician"])
def my_submissions():
    status = request.args.get("status")
    return jsonify({"success": True, "data": list_my_submissions(g.current_business, g.current_user, status)}), 200


@technician_expenses_bp.route("/business", methods=["GET"])
@business_required(allowed_roles=["owner", "manager"])
def business_submissions():
    status = request.args.get("status", "pending")
    if status not in {"all", "pending", "approved", "rejected"}:
        return _error("Invalid status filter", 400)
    job_id = request.args.get("job_id")
    job_uuid = _uuid(job_id) if job_id else None
    if job_id and not job_uuid:
        return _error("Invalid service job ID", 400)
    rows = list_business_submissions(g.current_business, None if status == "all" else status, job_uuid)
    return jsonify({"success": True, "data": rows}), 200


@technician_expenses_bp.route("/<submission_id>/review", methods=["PATCH"])
@business_required(allowed_roles=["owner", "manager"])
def review(submission_id):
    submission_uuid = _uuid(submission_id)
    data = request.get_json(silent=True)
    if not submission_uuid:
        return _error("Invalid submission ID", 400)
    if not isinstance(data, dict):
        return _error("Valid JSON body required", 400)
    try:
        result = review_submission(
            submission_uuid, g.current_business, g.current_user,
            data.get("decision"), data.get("review_notes"),
        )
        return jsonify({"success": True, "message": "Expense submission reviewed", "data": result}), 200
    except ValueError as exc:
        db.session.rollback()
        return _error(str(exc), 400)
    except LookupError as exc:
        db.session.rollback()
        return _error(str(exc), 404)
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Technician expense review failed")
        return _error("Unable to review expense submission", 500)
