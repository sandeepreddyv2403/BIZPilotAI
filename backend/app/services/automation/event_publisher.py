from app.extensions import db
from app.models.automation import AutomationEventOutbox


def publish_automation_event(
    business_id,
    event_type,
    payload,
    aggregate_type=None,
    aggregate_id=None,
):
    """
    Add a domain event to the outbox using the caller's current transaction.
    Do not commit here: the business change and event must commit atomically.
    """
    if not isinstance(event_type, str) or not event_type.strip():
        raise ValueError("event_type is required")
    if not isinstance(payload, dict):
        raise ValueError("event payload must be an object")

    event = AutomationEventOutbox(
        business_id=business_id,
        event_type=event_type.strip(),
        aggregate_type=aggregate_type,
        aggregate_id=str(aggregate_id) if aggregate_id is not None else None,
        event_payload=payload,
        status="pending",
        retry_count=0,
    )
    db.session.add(event)
    return event
