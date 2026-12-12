"""Business-scoped in-app notification center.

Reuses AutomationActionItem so existing automation notification actions remain
compatible. No new table or migration is required.
"""

from uuid import UUID

from flask import Blueprint, g, jsonify, request
from sqlalchemy import or_

from app.extensions import db
from app.middleware.auth_required import business_required
from app.models.automation_action_item import AutomationActionItem

notification_center_bp = Blueprint("notification_center", __name__)

ALLOWED_ROLES = ["owner", "manager", "technician"]
ALLOWED_PRIORITIES = {"critical", "high", "normal", "low"}


def _error(message, status):
    return jsonify({"success": False, "message": message}), status


def _notification_priority(metadata):
    """Resolve priority from existing metadata without adding DB columns."""
    payload = metadata.get("event_payload") if isinstance(metadata.get("event_payload"), dict) else {}
    raw = (
        metadata.get("priority")
        or metadata.get("severity")
        or payload.get("priority")
        or payload.get("severity")
        or "normal"
    )
    value = str(raw).strip().lower()
    aliases = {
        "urgent": "critical",
        "emergency": "critical",
        "danger": "critical",
        "important": "high",
        "medium": "normal",
        "default": "normal",
        "minor": "low",
    }
    value = aliases.get(value, value)
    return value if value in ALLOWED_PRIORITIES else "normal"


def _serialize(row):
    metadata = row.metadata_json if isinstance(row.metadata_json, dict) else {}
    event_payload = metadata.get("event_payload") if isinstance(metadata.get("event_payload"), dict) else {}
    event_type = metadata.get("event_type") or event_payload.get("event_type")
    entity_type = metadata.get("entity_type")
    entity_id = metadata.get("entity_id")
    return {
        "id": str(row.id),
        "type": row.action_type,
        "title": row.title,
        "message": row.message or "",
        "is_read": bool(row.is_read),
        "category": metadata.get("category") or event_type or "general",
        "priority": _notification_priority(metadata),
        "entity_type": entity_type,
        "entity_id": str(entity_id) if entity_id else None,
        "metadata": metadata,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "due_at": row.due_at.isoformat() if row.due_at else None,
    }


def _base_query():
    return AutomationActionItem.query.filter_by(
        business_id=g.current_business.id,
        recipient_user_id=g.current_user.id,
        action_type="notification",
    )


@notification_center_bp.get("")
@notification_center_bp.get("/")
@business_required(allowed_roles=ALLOWED_ROLES)
def list_notifications():
    """Return the signed-in user's notifications, newest first."""
    status = (request.args.get("status") or "all").strip().lower()
    if status not in {"all", "unread", "read"}:
        return _error("Invalid status filter. Use all, unread or read.", 400)

    try:
        page = max(1, int(request.args.get("page", 1)))
        per_page = min(100, max(1, int(request.args.get("per_page", 30))))
    except (TypeError, ValueError):
        return _error("page and per_page must be valid integers", 400)

    query = _base_query()
    if status == "unread":
        query = query.filter(AutomationActionItem.is_read.is_(False))
    elif status == "read":
        query = query.filter(AutomationActionItem.is_read.is_(True))

    search = (request.args.get("search") or "").strip()
    if search:
        term = f"%{search[:100]}%"
        query = query.filter(or_(
            AutomationActionItem.title.ilike(term),
            AutomationActionItem.message.ilike(term),
        ))

    total = query.count()
    rows = (query.order_by(AutomationActionItem.created_at.desc())
            .offset((page - 1) * per_page).limit(per_page).all())

    unread_count = _base_query().filter(
        AutomationActionItem.is_read.is_(False)
    ).count()

    return jsonify({
        "success": True,
        "data": [_serialize(row) for row in rows],
        "pagination": {
            "page": page,
            "per_page": per_page,
            "total": total,
            "pages": (total + per_page - 1) // per_page,
        },
        "unread_count": unread_count,
    }), 200


@notification_center_bp.get("/unread-count")
@business_required(allowed_roles=ALLOWED_ROLES)
def unread_count():
    count = _base_query().filter(
        AutomationActionItem.is_read.is_(False)
    ).count()
    return jsonify({"success": True, "data": {"unread_count": count}}), 200


@notification_center_bp.patch("/<item_id>/read")
@business_required(allowed_roles=ALLOWED_ROLES)
def mark_notification_read(item_id):
    try:
        notification_uuid = UUID(str(item_id))
    except (ValueError, TypeError, AttributeError):
        return _error("Invalid notification ID", 400)

    row = _base_query().filter_by(id=notification_uuid).first()
    if not row:
        return _error("Notification not found", 404)

    if not row.is_read:
        row.is_read = True
        db.session.commit()

    return jsonify({"success": True, "data": _serialize(row)}), 200


@notification_center_bp.patch("/read-all")
@business_required(allowed_roles=ALLOWED_ROLES)
def mark_all_notifications_read():
    updated = (_base_query()
               .filter(AutomationActionItem.is_read.is_(False))
               .update({AutomationActionItem.is_read: True}, synchronize_session=False))
    db.session.commit()
    return jsonify({
        "success": True,
        "message": "All notifications marked as read",
        "data": {"updated_count": int(updated)},
    }), 200
