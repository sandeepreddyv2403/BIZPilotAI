from datetime import datetime, timezone, timedelta
from decimal import Decimal, InvalidOperation

from sqlalchemy import and_, or_

from app.extensions import db
from app.models.automation import (
    AutomationEventOutbox, AutomationWorkflow, AutomationExecution,
    AutomationExecutionStep,
)
from app.models.automation_action_item import AutomationActionItem
from app.models.business_member import BusinessMember
from app.services.customer_communication_service import (
    queue_messages_for_event,
)
MAX_RETRIES = 5


def _field_value(payload, field):
    section, key = field.split(".", 1)
    return (payload.get(section) or {}).get(key)


def _compare(actual, operator, expected=None):
    if operator == "is_empty":
        return actual is None or actual == ""
    if operator == "is_not_empty":
        return not (actual is None or actual == "")
    if operator == "equals":
        return actual == expected
    if operator == "not_equals":
        return actual != expected
    if operator == "contains":
        if actual is None:
            return False
        if isinstance(actual, (list, tuple, set, dict, str)):
            return expected in actual
        return False
    if operator in {"greater_than", "less_than"}:
        try:
            left, right = Decimal(str(actual)), Decimal(str(expected))
        except (InvalidOperation, TypeError, ValueError):
            return False
        return left > right if operator == "greater_than" else left < right
    return False


def evaluate_conditions(conditions, payload):
    conditions = conditions or {"operator": "AND", "rules": []}
    rules = conditions.get("rules", [])
    outcomes = [
        _compare(_field_value(payload, rule["field"]), rule["operator"], rule.get("value"))
        for rule in rules
    ]
    return all(outcomes) if conditions.get("operator", "AND") == "AND" else any(outcomes)


def _recipient_ids(business_id, recipient, customer_id=None):
    if recipient == "customer":
        # Customers are contacts, not platform users. In-app delivery is therefore
        # not fabricated; customer notification requires a configured external provider.
        return []
    query = BusinessMember.query.filter_by(business_id=business_id, is_active=True)
    if recipient == "business_owner":
        query = query.filter(BusinessMember.role == "owner")
    elif recipient == "business_managers":
        query = query.filter(BusinessMember.role.in_(["owner", "manager"]))
    else:
        return []
    return [row.user_id for row in query.all()]


def _render(text, payload):
    if not isinstance(text, str):
        return ""
    values = {
        "job_number": (payload.get("job") or {}).get("job_number", ""),
        "job_status": (payload.get("job") or {}).get("status", ""),
        "customer_name": (payload.get("customer") or {}).get("name", ""),
    }
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", str(value or ""))
    return text[:2000]


def _execute_action(action, workflow, execution, payload):
    config = action.get("config") or {}
    action_type = action["type"]
    title = _render(config.get("title") or config.get("message") or ("BizPilot notification" if action_type == "notification.create" else "Automation task"), payload)[:180]
    message = _render(config.get("message", ""), payload)
    recipient = config.get("recipient") or config.get("assignee") or "business_owner"
    recipients = _recipient_ids(workflow.business_id, recipient)

    if action_type == "notification.create":
        if recipient == "customer":
            raise ValueError("Customer notifications require an external messaging provider; none is configured")
        if not recipients:
            raise ValueError("No active recipient users found for this notification")
        for user_id in recipients:
            db.session.add(AutomationActionItem(
                business_id=workflow.business_id, workflow_id=workflow.id,
                execution_id=execution.id, action_type="notification",
                recipient_user_id=user_id, title=title, message=message,
                metadata_json={"event_payload": payload},
            ))
        return {"created": len(recipients), "recipient": recipient}

    if action_type == "task.create":
        if recipient == "customer":
            raise ValueError("Tasks must be assigned to a business user")
        if not recipients:
            raise ValueError("No active task assignees found")
        due_at = None
        delay = config.get("delay_minutes", 0)
        if isinstance(delay, int) and 0 <= delay <= 10080:
            due_at = datetime.now(timezone.utc) + timedelta(minutes=delay)
        for user_id in recipients:
            db.session.add(AutomationActionItem(
                business_id=workflow.business_id, workflow_id=workflow.id,
                execution_id=execution.id, action_type="task",
                recipient_user_id=user_id, title=title, message=message,
                due_at=due_at, metadata_json={"event_payload": payload},
            ))
        return {"created": len(recipients), "recipient": recipient}

    raise ValueError("Unsupported action type")



def _create_system_notifications(event, payload):
    """Create idempotent in-app alerts using the existing action-item storage.

    A single archived system workflow provides the required workflow/execution
    foreign keys; it is deliberately excluded from normal workflow execution.
    """
    event_type = event.event_type
    job = payload.get("job") or {}
    expense = payload.get("expense") or {}
    item = payload.get("item") or {}
    reminder = payload.get("reminder") or {}

    rules = {
        "service_job.created": ("business", "New service job", lambda: f"Job {job.get('job_number') or ''} has been created."),
        "service_job.status_changed": ("business", "Service job updated", lambda: f"Job {job.get('job_number') or ''} status changed to {job.get('status') or 'updated'}."),
        "service_job.assignment_changed": ("business", "Job assignment updated", lambda: f"Job {job.get('job_number') or ''} assignment has changed."),
        "technician_expense.submitted": ("business", "Technician expense submitted", lambda: f"{expense.get('technician_name') or 'A technician'} submitted an expense of {expense.get('total_cost') or ''} for job {expense.get('job_number') or ''}."),
        "technician_expense.approved": ("technician", "Expense approved", lambda: f"Your expense for job {expense.get('job_number') or ''} was approved."),
        "technician_expense.rejected": ("technician", "Expense rejected", lambda: f"Your expense for job {expense.get('job_number') or ''} was rejected. {expense.get('review_notes') or ''}"),
        "inventory.low_stock": ("business", "Low stock alert", lambda: f"{item.get('part_name') or 'An inventory item'} is low on stock. Available: {item.get('quantity_on_hand', '0')} {item.get('unit') or ''}."),
        "service_reminder.due": ("business", "Customer service reminder due", lambda: f"Reminder due: {reminder.get('title') or 'Service reminder'} for {reminder.get('customer_name') or 'a customer'}."),
    }
    rule = rules.get(event_type)
    if not rule:
        return 0

    recipient_kind, title, message_factory = rule
    if recipient_kind == "technician":
        recipient_id = expense.get("technician_user_id")
        recipient_ids = [recipient_id] if recipient_id else []
    else:
        members = BusinessMember.query.filter_by(
            business_id=event.business_id, is_active=True
        ).filter(BusinessMember.role.in_(["owner", "manager"])).all()
        recipient_ids = list(dict.fromkeys(row.user_id for row in members))

    if not recipient_ids:
        return 0

    # One hidden, archived workflow per business satisfies existing FK constraints.
    system_workflow = AutomationWorkflow.query.filter_by(
        business_id=event.business_id, name="BizPilot System Notifications",
        is_archived=True,
    ).first()
    if system_workflow is None:
        owner = BusinessMember.query.filter_by(
            business_id=event.business_id, role="owner", is_active=True
        ).first()
        creator_id = owner.user_id if owner else recipient_ids[0]
        system_workflow = AutomationWorkflow(
            business_id=event.business_id, name="BizPilot System Notifications",
            description="Internal notification record owner; not a user-configurable workflow.",
            source_type="custom", trigger_type="system.notification",
            workflow_definition={"conditions": {"operator": "AND", "rules": []}, "actions": []},
            status="paused", is_archived=True, created_by=creator_id,
        )
        db.session.add(system_workflow)
        db.session.flush()

    execution = AutomationExecution.query.filter_by(
        workflow_id=system_workflow.id, event_id=event.id
    ).first()
    if execution is not None:
        return 0

    now = datetime.now(timezone.utc)
    execution = AutomationExecution(
        business_id=event.business_id, workflow_id=system_workflow.id,
        event_id=event.id, status="success", attempt_count=1,
        started_at=now, completed_at=now,
    )
    db.session.add(execution)
    db.session.flush()

    message = str(message_factory())[:2000]
    category = event_type.split(".", 1)[0]
    for user_id in recipient_ids:
        db.session.add(AutomationActionItem(
            business_id=event.business_id, workflow_id=system_workflow.id,
            execution_id=execution.id, action_type="notification",
            recipient_user_id=user_id, title=title[:180], message=message,
            metadata_json={
                "category": category, "event_type": event_type,
                "event_id": str(event.id), "event_payload": payload,
            },
        ))
    return len(recipient_ids)


def _process_event(event):
    workflows = AutomationWorkflow.query.filter_by(
        business_id=event.business_id, trigger_type=event.event_type,
        status="active", is_archived=False,
    ).all()
    payload = event.event_payload or {}
    _create_system_notifications(event, payload)
    customer_events = {
        "service_job.created",
        "service_job.status_changed",
        "service_job.assignment_changed",
    }

    if event.event_type in customer_events:
        job_data = payload.get("job") or {}
        customer_data = payload.get("customer") or {}

        customer_id = customer_data.get("id")
        job_id = job_data.get("id")

        if customer_id:
            queue_messages_for_event(
                business_id=event.business_id,
                event_type=event.event_type,
                customer_id=customer_id,
                service_job_id=job_id,
                source_event_id=event.id,
                event_payload=payload,
            )
    for workflow in workflows:
        # Unique (workflow_id, event_id) is also enforced in PostgreSQL.
        execution = AutomationExecution(
            business_id=event.business_id, workflow_id=workflow.id,
            event_id=event.id, status="running", attempt_count=1,
            started_at=datetime.now(timezone.utc),
        )
        db.session.add(execution)
        db.session.flush()
        definition = workflow.workflow_definition or {}
        if not evaluate_conditions(definition.get("conditions"), payload):
            execution.status = "skipped"
            execution.completed_at = datetime.now(timezone.utc)
            continue
        failed = False
        for action in definition.get("actions", []):
            started = datetime.now(timezone.utc)
            step = AutomationExecutionStep(
                business_id=event.business_id, execution_id=execution.id,
                step_key=action.get("id", "action"), step_type="action",
                status="running", input_data=action, output_data={},
                started_at=started,
            )
            db.session.add(step)
            db.session.flush()
            try:
                output = _execute_action(action, workflow, execution, payload)
                step.status = "success"
                step.output_data = output
            except Exception as exc:
                step.status = "failed"
                step.error_message = str(exc)[:2000]
                execution.error_message = str(exc)[:2000]
                failed = True
            step.completed_at = datetime.now(timezone.utc)
            if failed:
                break
        execution.status = "failed" if failed else "success"
        execution.completed_at = datetime.now(timezone.utc)


def process_outbox_batch(limit=25):
    """Process pending events; PostgreSQL SKIP LOCKED supports multiple workers."""
    processed = 0
    for _ in range(max(1, min(int(limit), 100))):
        event_id = None
        try:
            now = datetime.now(timezone.utc)
            event = (AutomationEventOutbox.query
                .filter(AutomationEventOutbox.status == "pending")
                .filter(or_(AutomationEventOutbox.next_retry_at.is_(None), AutomationEventOutbox.next_retry_at <= now))
                .order_by(AutomationEventOutbox.created_at.asc())
                .with_for_update(skip_locked=True)
                .first())
            if event is None:
                db.session.rollback()
                break
            event_id = event.id
            event.status = "processing"
            db.session.flush()
            _process_event(event)
            event.status = "processed"
            event.processed_at = datetime.now(timezone.utc)
            db.session.commit()
            processed += 1
        except Exception:
            db.session.rollback()
            # Re-lock and schedule retry in a fresh transaction.
            if event_id is None:
                raise
            retry_event = db.session.get(AutomationEventOutbox, event_id)
            if retry_event is not None and retry_event.status != "processed":
                retry_event.retry_count += 1
                if retry_event.retry_count >= MAX_RETRIES:
                    retry_event.status = "failed"
                else:
                    retry_event.status = "pending"
                    retry_event.next_retry_at = datetime.now(timezone.utc) + timedelta(seconds=min(3600, 30 * (2 ** (retry_event.retry_count - 1))))
                db.session.commit()
            else:
                db.session.rollback()
            processed += 1
    return processed
