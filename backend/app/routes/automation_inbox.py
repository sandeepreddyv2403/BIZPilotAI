from flask import Blueprint, jsonify, request, g
from app.extensions import db
from app.middleware.auth_required import business_required
from app.models.automation_action_item import AutomationActionItem

automation_inbox_bp = Blueprint("automation_inbox", __name__)


def _item(row):
    return {"id": str(row.id), "type": row.action_type, "title": row.title,
            "message": row.message, "is_read": row.is_read,
            "due_at": row.due_at.isoformat() if row.due_at else None,
            "created_at": row.created_at.isoformat() if row.created_at else None,
            "workflow_id": str(row.workflow_id), "execution_id": str(row.execution_id)}


@automation_inbox_bp.get("/inbox")
@business_required(allowed_roles=["owner", "manager", "technician"])
def list_inbox():
    rows = (AutomationActionItem.query.filter_by(
        business_id=g.current_business.id, recipient_user_id=g.current_user.id
    ).order_by(AutomationActionItem.created_at.desc()).limit(100).all())
    return jsonify({"success": True, "data": [_item(row) for row in rows]}), 200


@automation_inbox_bp.post("/inbox/<item_id>/read")
@business_required(allowed_roles=["owner", "manager", "technician"])
def mark_read(item_id):
    row = AutomationActionItem.query.filter_by(
        id=item_id, business_id=g.current_business.id,
        recipient_user_id=g.current_user.id, action_type="notification"
    ).first()
    if not row:
        return jsonify({"success": False, "message": "Notification not found"}), 404
    row.is_read = True
    db.session.commit()
    return jsonify({"success": True, "data": _item(row)}), 200
