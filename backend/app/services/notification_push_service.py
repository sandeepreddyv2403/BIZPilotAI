from datetime import datetime, timezone

import requests
from sqlalchemy import or_

from app.extensions import db
from app.models.automation_action_item import AutomationActionItem
from app.models.notification_preference import NotificationPreference, ExpoPushToken

EXPO_PUSH_URL = "https://exp.host/--/api/v2/push/send"
CATEGORY_FIELDS = {
    "jobs": "push_jobs",
    "expenses": "push_expenses",
    "inventory": "push_inventory",
    "reminders": "push_reminders",
    "general": "push_general",
}


def _category(metadata):
    payload = (metadata or {}).get("event_payload") or {}
    event_type = str(payload.get("event_type") or "").lower()
    if "expense" in event_type or "expense" in payload:
        return "expenses"
    if "inventory" in event_type or "item" in payload:
        return "inventory"
    if "reminder" in event_type or "reminder" in payload:
        return "reminders"
    if "service_job" in event_type or "job" in payload:
        return "jobs"
    return "general"


def _send(messages):
    if not messages:
        return
    response = requests.post(
        EXPO_PUSH_URL,
        json=messages,
        headers={"Accept": "application/json", "Content-Type": "application/json"},
        timeout=12,
    )
    response.raise_for_status()
    body = response.json()
    if body.get("data") is None:
        raise RuntimeError("Expo push service returned an unexpected response")


def process_push_notifications(limit=50):
    """Send pending in-app notification records to registered Expo devices."""
    sent = 0
    rows = (
        AutomationActionItem.query
        .filter(
            AutomationActionItem.action_type == "notification",
            AutomationActionItem.push_sent_at.is_(None),
            AutomationActionItem.recipient_user_id.isnot(None),
        )
        .order_by(AutomationActionItem.created_at.asc())
        .with_for_update(skip_locked=True)
        .limit(max(1, min(int(limit), 100)))
        .all()
    )

    for row in rows:
        pref = NotificationPreference.query.filter_by(
            business_id=row.business_id,
            user_id=row.recipient_user_id,
        ).first()
        category = _category(row.metadata_json)
        preference_field = CATEGORY_FIELDS[category]
        if pref is not None and not getattr(pref, preference_field):
            row.push_sent_at = datetime.now(timezone.utc)
            continue

        tokens = ExpoPushToken.query.filter_by(
            business_id=row.business_id,
            user_id=row.recipient_user_id,
            is_active=True,
        ).all()
        if not tokens:
            # Keep pending; a device may register later.
            continue

        messages = [{
            "to": token.expo_push_token,
            "sound": "default",
            "title": row.title[:180],
            "body": (row.message or "")[:1000],
            "data": {"notification_id": str(row.id), "category": category},
            "priority": "high",
        } for token in tokens]

        try:
            _send(messages)
            row.push_sent_at = datetime.now(timezone.utc)
            sent += 1
        except Exception:
            # Leave unmarked so a later worker cycle can retry.
            db.session.rollback()
            raise

    db.session.commit()
    return sent
