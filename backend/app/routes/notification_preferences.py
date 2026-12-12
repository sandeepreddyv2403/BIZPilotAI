from flask import Blueprint, jsonify, request, g

from app.extensions import db
from app.middleware.auth_required import business_required
from app.models.notification_preference import NotificationPreference, ExpoPushToken

notification_preferences_bp = Blueprint("notification_preferences", __name__)

PREFERENCE_FIELDS = {
    "push_jobs", "push_expenses", "push_inventory", "push_reminders", "push_general"
}


def _serialize_preferences(row):
    return {
        "push_jobs": row.push_jobs,
        "push_expenses": row.push_expenses,
        "push_inventory": row.push_inventory,
        "push_reminders": row.push_reminders,
        "push_general": row.push_general,
    }


def _get_or_create_preferences():
    row = NotificationPreference.query.filter_by(
        business_id=g.current_business.id,
        user_id=g.current_user.id,
    ).first()
    if row is None:
        row = NotificationPreference(
            business_id=g.current_business.id,
            user_id=g.current_user.id,
        )
        db.session.add(row)
        db.session.commit()
    return row


@notification_preferences_bp.get("")
@business_required()
def get_preferences():
    row = _get_or_create_preferences()
    tokens = ExpoPushToken.query.filter_by(
        business_id=g.current_business.id,
        user_id=g.current_user.id,
        is_active=True,
    ).all()
    return jsonify({
        "success": True,
        "data": {
            "preferences": _serialize_preferences(row),
            "registered_devices": len(tokens),
        },
    }), 200


@notification_preferences_bp.put("")
@business_required()
def update_preferences():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"success": False, "message": "Valid JSON body required"}), 400

    unknown = set(data) - PREFERENCE_FIELDS
    if unknown:
        return jsonify({"success": False, "message": "Unsupported preference field"}), 400
    if any(not isinstance(value, bool) for value in data.values()):
        return jsonify({"success": False, "message": "Preference values must be true or false"}), 400

    row = _get_or_create_preferences()
    for key, value in data.items():
        setattr(row, key, value)
    db.session.commit()
    return jsonify({"success": True, "data": {"preferences": _serialize_preferences(row)}}), 200


@notification_preferences_bp.post("/device-token")
@business_required()
def register_device_token():
    data = request.get_json(silent=True) or {}
    token = data.get("expo_push_token")
    platform = data.get("platform", "unknown")
    device_id = data.get("device_id")

    if not isinstance(token, str) or not token.strip() or len(token) > 255:
        return jsonify({"success": False, "message": "Valid Expo push token is required"}), 400
    if not (token.startswith("ExponentPushToken[") or token.startswith("ExpoPushToken[")):
        return jsonify({"success": False, "message": "Token is not a valid Expo push token"}), 400
    if platform not in {"ios", "android", "web", "unknown"}:
        return jsonify({"success": False, "message": "Unsupported platform"}), 400
    if device_id is not None and (not isinstance(device_id, str) or len(device_id) > 180):
        return jsonify({"success": False, "message": "Invalid device identifier"}), 400

    row = ExpoPushToken.query.filter_by(expo_push_token=token.strip()).first()
    if row is None:
        row = ExpoPushToken(
            business_id=g.current_business.id,
            user_id=g.current_user.id,
            expo_push_token=token.strip(),
        )
        db.session.add(row)

    row.business_id = g.current_business.id
    row.user_id = g.current_user.id
    row.device_id = device_id
    row.platform = platform
    row.is_active = True
    db.session.commit()

    return jsonify({"success": True, "message": "Device registered for push notifications"}), 200


@notification_preferences_bp.delete("/device-token")
@business_required()
def unregister_device_token():
    data = request.get_json(silent=True) or {}
    token = data.get("expo_push_token")
    query = ExpoPushToken.query.filter_by(
        business_id=g.current_business.id,
        user_id=g.current_user.id,
    )
    if isinstance(token, str) and token.strip():
        query = query.filter_by(expo_push_token=token.strip())
    rows = query.all()
    for row in rows:
        row.is_active = False
    db.session.commit()
    return jsonify({"success": True, "message": "Device registration removed"}), 200
