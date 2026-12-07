import uuid
from flask import Blueprint, request, jsonify, g, current_app
from sqlalchemy.exc import IntegrityError
from app.extensions import db
from app.middleware.auth_required import business_required
from app.services.job_checklist_service import (
    list_templates, create_template, get_job_checklist,
    attach_template, update_checklist_item,
)

job_checklists_bp = Blueprint("job_checklists", __name__)


def _error(message, status):
    return jsonify({"success": False, "message": message}), status


def _uuid(value, label):
    try:
        return uuid.UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        raise ValueError(f"Invalid {label}")


@job_checklists_bp.route("/templates", methods=["GET"])
@business_required(allowed_roles=["owner", "manager", "technician"])
def templates_list():
    include_inactive = request.args.get("include_inactive", "false").lower() == "true"
    if include_inactive and g.current_membership.role == "technician":
        return _error("Insufficient permissions", 403)
    return jsonify({"success": True, "data": list_templates(g.current_business, include_inactive)}), 200


@job_checklists_bp.route("/templates", methods=["POST"])
@business_required(allowed_roles=["owner", "manager"])
def templates_create():
    data = request.get_json(silent=True) or {}
    try:
        result = create_template(g.current_business, g.current_user, data)
        return jsonify({"success": True, "message": "Checklist template created", "data": result}), 201
    except ValueError as error:
        db.session.rollback()
        return _error(str(error), 400)
    except IntegrityError:
        db.session.rollback()
        return _error("A checklist template with this name already exists", 409)
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Checklist template creation failed")
        return _error("Unable to create checklist template", 500)


@job_checklists_bp.route("/jobs/<job_id>", methods=["GET"])
@business_required(allowed_roles=["owner", "manager", "technician"])
def job_checklist_get(job_id):
    try:
        job_uuid = _uuid(job_id, "service job ID")
        result = get_job_checklist(job_uuid, g.current_business, g.current_user, g.current_membership.role)
        return jsonify({"success": True, "data": result}), 200
    except ValueError as error:
        return _error(str(error), 400)
    except LookupError as error:
        return _error(str(error), 404)


@job_checklists_bp.route("/jobs/<job_id>/attach", methods=["POST"])
@business_required(allowed_roles=["owner", "manager"])
def job_checklist_attach(job_id):
    data = request.get_json(silent=True) or {}
    try:
        job_uuid = _uuid(job_id, "service job ID")
        template_uuid = _uuid(data.get("template_id"), "template ID")
        result = attach_template(job_uuid, template_uuid, g.current_business, g.current_user, g.current_membership.role)
        return jsonify({"success": True, "message": "Checklist attached to service job", "data": result}), 201
    except ValueError as error:
        db.session.rollback()
        return _error(str(error), 400)
    except LookupError as error:
        db.session.rollback()
        return _error(str(error), 404)
    except PermissionError as error:
        db.session.rollback()
        return _error(str(error), 403)
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Unable to attach job checklist")
        return _error("Unable to attach checklist", 500)


@job_checklists_bp.route("/jobs/<job_id>/items/<item_id>", methods=["PATCH"])
@business_required(allowed_roles=["owner", "manager", "technician"])
def job_checklist_item_update(job_id, item_id):
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return _error("Valid JSON body required", 400)
    try:
        job_uuid = _uuid(job_id, "service job ID")
        item_uuid = _uuid(item_id, "checklist item ID")
        result = update_checklist_item(job_uuid, item_uuid, g.current_business, g.current_user, g.current_membership.role, data)
        return jsonify({"success": True, "message": "Checklist item updated", "data": result}), 200
    except ValueError as error:
        db.session.rollback()
        return _error(str(error), 400)
    except LookupError as error:
        db.session.rollback()
        return _error(str(error), 404)
    except PermissionError as error:
        db.session.rollback()
        return _error(str(error), 403)
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Checklist item update failed")
        return _error("Unable to update checklist item", 500)
