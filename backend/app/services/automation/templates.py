from app.extensions import db
from app.models.automation import AutomationTemplate

# Templates are versioned definitions. A workflow copies the definition at
# creation time, so changing a catalogue template never mutates existing workflows.
BUILTIN_TEMPLATES = [
    {
        "id": "job_completion_customer_followup",
        "name": "Customer follow-up after job completion",
        "description": "Prepare a customer follow-up when a service job is completed.",
        "category": "customer",
        "definition": {
            "version": 1,
            "trigger": {"type": "service_job.status_changed"},
            "conditions": {"operator": "AND", "rules": [
                {"field": "job.status", "operator": "equals", "value": "delivered"}
            ]},
            "actions": [
                {"id": "create_followup", "type": "task.create",
                 "config": {"title": "Follow up with customer", "assignee": "business_owner"}}
            ]
        }
    },
    {
        "id": "high_priority_job_alert",
        "name": "High-priority job alert",
        "description": "Create an owner alert when a high-priority job is created.",
        "category": "jobs",
        "definition": {
            "version": 1,
            "trigger": {"type": "service_job.created"},
            "conditions": {"operator": "AND", "rules": [
                {"field": "job.priority", "operator": "equals", "value": "high"}
            ]},
            "actions": [
                {"id": "notify_owner", "type": "notification.create",
                 "config": {"recipient": "business_owner", "message": "A high-priority service job was created."}}
            ]
        }
    },
    {
        "id": "overdue_job_manager_alert",
        "name": "Overdue job escalation",
        "description": "Alert the manager when a job passes its expected delivery time.",
        "category": "jobs",
        "definition": {
            "version": 1,
            "trigger": {"type": "schedule.job_deadline_check"},
            "conditions": {"operator": "AND", "rules": [
                {"field": "job.is_overdue", "operator": "equals", "value": True}
            ]},
            "actions": [
                {"id": "alert_manager", "type": "notification.create",
                 "config": {"recipient": "business_managers", "message": "A service job is overdue."}}
            ]
        }
    },
    {
        "id": "appointment_reminder",
        "name": "Appointment reminder",
        "description": "Queue a reminder before a scheduled on-site appointment.",
        "category": "appointments",
        "definition": {
            "version": 1,
            "trigger": {"type": "schedule.appointment_reminder"},
            "conditions": {"operator": "AND", "rules": [
                {"field": "job.visit_status", "operator": "equals", "value": "scheduled"}
            ]},
            "actions": [
                {"id": "notify_customer", "type": "notification.create",
                 "config": {"recipient": "customer", "message": "Your service appointment is coming up."}}
            ]
        }
    },
    {
        "id": "payment_due_owner_alert",
        "name": "Payment due alert",
        "description": "Alert the owner when a payment becomes overdue.",
        "category": "payments",
        "definition": {
            "version": 1,
            "trigger": {"type": "payment.overdue"},
            "conditions": {"operator": "AND", "rules": []},
            "actions": [
                {"id": "notify_owner", "type": "notification.create",
                 "config": {"recipient": "business_owner", "message": "A customer payment is overdue."}}
            ]
        }
    },
]


def ensure_builtin_templates():
    changed = False
    for item in BUILTIN_TEMPLATES:
        row = db.session.get(AutomationTemplate, item["id"])
        if row is None:
            row = AutomationTemplate(**item, version=1, is_active=True)
            db.session.add(row)
            changed = True
    if changed:
        db.session.commit()


def get_builtin_template_definition(template_id):
    return next((item for item in BUILTIN_TEMPLATES if item["id"] == template_id), None)
