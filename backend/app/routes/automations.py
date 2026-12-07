import uuid
from flask import Blueprint, jsonify, request, g, current_app
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.middleware.auth_required import business_required
from app.models.automation import (
    AutomationTemplate, AutomationExecution, AutomationAuditLog, AutomationWorkflow,
)
from app.services.automation.templates import ensure_builtin_templates
from app.services.automation.workflow_service import (
    create_workflow, get_workflow, update_workflow,
    set_workflow_status, workflow_dict,
)

automations_bp = Blueprint("automations", __name__)


def error(message, status):
    return jsonify({"success": False, "message": message}), status


def parse_id(value):
    try:
        return uuid.UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        return None


@automations_bp.get("/templates")
@business_required(allowed_roles=["owner", "manager"])
def list_templates():
    try:
        ensure_builtin_templates()
        rows = AutomationTemplate.query.filter_by(is_active=True).order_by(
            AutomationTemplate.category, AutomationTemplate.name
        ).all()
        return jsonify({"success": True, "data": [{
            "id": row.id, "name": row.name, "description": row.description,
            "category": row.category, "version": row.version,
            "definition": row.definition,
        } for row in rows]}), 200
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Automation template listing failed")
        return error("Unable to load automation templates", 500)


@automations_bp.get("")
@business_required(allowed_roles=["owner", "manager"])
def list_workflows():
    rows = AutomationWorkflow.query.filter_by(
        business_id=g.current_business.id, is_archived=False
    ).order_by(AutomationWorkflow.updated_at.desc()).all()
    return jsonify({"success": True, "data": [workflow_dict(row) for row in rows]}), 200


@automations_bp.post("")
@business_required(allowed_roles=["owner", "manager"])
def add_workflow():
    try:
        row = create_workflow(request.get_json(silent=True), g.current_business, g.current_user)
        return jsonify({"success": True, "message": "Automation saved as draft", "data": workflow_dict(row)}), 201
    except ValueError as exc:
        db.session.rollback()
        return error(str(exc), 400)
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Automation creation failed")
        return error("Unable to create automation", 500)


@automations_bp.get("/<workflow_id>")
@business_required(allowed_roles=["owner", "manager"])
def workflow_details(workflow_id):
    row = get_workflow(workflow_id, g.current_business)
    if not row:
        return error("Automation not found", 404)
    return jsonify({"success": True, "data": workflow_dict(row)}), 200


@automations_bp.put("/<workflow_id>")
@business_required(allowed_roles=["owner", "manager"])
def edit_workflow(workflow_id):
    row = get_workflow(workflow_id, g.current_business)
    if not row:
        return error("Automation not found", 404)
    try:
        row = update_workflow(row, request.get_json(silent=True), g.current_business, g.current_user)
        return jsonify({"success": True, "message": "Automation updated", "data": workflow_dict(row)}), 200
    except ValueError as exc:
        db.session.rollback()
        return error(str(exc), 400)
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Automation update failed")
        return error("Unable to update automation", 500)


@automations_bp.post("/<workflow_id>/enable")
@business_required(allowed_roles=["owner", "manager"])
def enable_workflow(workflow_id):
    row = get_workflow(workflow_id, g.current_business)
    if not row:
        return error("Automation not found", 404)
    try:
        row = set_workflow_status(row, "active", g.current_business, g.current_user)
        return jsonify({"success": True, "data": workflow_dict(row)}), 200
    except ValueError as exc:
        return error(str(exc), 400)
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Automation enable failed")
        return error("Unable to enable automation", 500)


@automations_bp.post("/<workflow_id>/pause")
@business_required(allowed_roles=["owner", "manager"])
def pause_workflow(workflow_id):
    row = get_workflow(workflow_id, g.current_business)
    if not row:
        return error("Automation not found", 404)
    try:
        row = set_workflow_status(row, "paused", g.current_business, g.current_user)
        return jsonify({"success": True, "data": workflow_dict(row)}), 200
    except ValueError as exc:
        return error(str(exc), 400)
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Automation pause failed")
        return error("Unable to pause automation", 500)


@automations_bp.delete("/<workflow_id>")
@business_required(allowed_roles=["owner", "manager"])
def delete_workflow(workflow_id):
    row = get_workflow(workflow_id, g.current_business)
    if not row:
        return error("Automation not found", 404)
    try:
        row.status = "paused"
        row.is_archived = True
        row.updated_by = g.current_user.id
        db.session.add(AutomationAuditLog(
            business_id=g.current_business.id, workflow_id=row.id,
            actor_user_id=g.current_user.id, action="deleted",
            details={"soft_deleted": True},
        ))
        # Keep row and execution history; hide it from normal lists.
        db.session.commit()
        return jsonify({"success": True, "message": "Automation archived"}), 200
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Automation archive failed")
        return error("Unable to archive automation", 500)


@automations_bp.get("/<workflow_id>/executions")
@business_required(allowed_roles=["owner", "manager"])
def workflow_executions(workflow_id):
    row = get_workflow(workflow_id, g.current_business)
    if not row:
        return error("Automation not found", 404)
    try:
        page = max(1, int(request.args.get("page", "1")))
        per_page = min(100, max(1, int(request.args.get("per_page", "20"))))
    except ValueError:
        return error("Invalid pagination values", 400)
    query = AutomationExecution.query.filter_by(
        business_id=g.current_business.id, workflow_id=row.id
    ).order_by(AutomationExecution.created_at.desc())
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    return jsonify({"success": True, "data": {
        "items": [{
            "id": str(item.id), "status": item.status,
            "attempt_count": item.attempt_count,
            "error_message": item.error_message,
            "started_at": item.started_at.isoformat() if item.started_at else None,
            "completed_at": item.completed_at.isoformat() if item.completed_at else None,
            "created_at": item.created_at.isoformat() if item.created_at else None,
        } for item in pagination.items],
        "pagination": {"page": pagination.page, "pages": pagination.pages,
                       "total": pagination.total, "per_page": pagination.per_page}
    }}), 200
