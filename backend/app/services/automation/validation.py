import copy

ALLOWED_TRIGGERS = {
    "service_job.created",
    "service_job.status_changed",
    "service_job.assignment_changed",
    "schedule.job_deadline_check",
    "schedule.appointment_reminder",
    "payment.overdue",
}
ALLOWED_ACTIONS = {
    "notification.create",
    "task.create",
}
ALLOWED_OPERATORS = {
    "equals", "not_equals", "greater_than", "less_than",
    "contains", "is_empty", "is_not_empty",
}
ALLOWED_FIELDS = {
    "job.status", "job.priority", "job.is_overdue",
    "job.visit_status", "payment.status", "customer.email",
    "customer.phone",
}


def validate_definition(definition):
    if not isinstance(definition, dict):
        return "Workflow definition must be an object"

    if definition.get("version") != 1:
        return "Unsupported workflow definition version"

    trigger = definition.get("trigger")
    if not isinstance(trigger, dict) or trigger.get("type") not in ALLOWED_TRIGGERS:
        return "Select a supported trigger"

    conditions = definition.get("conditions", {"operator": "AND", "rules": []})
    if not isinstance(conditions, dict):
        return "Conditions must be an object"
    if conditions.get("operator") not in {"AND", "OR"}:
        return "Condition operator must be AND or OR"
    rules = conditions.get("rules", [])
    if not isinstance(rules, list) or len(rules) > 30:
        return "Conditions must contain at most 30 rules"
    for rule in rules:
        if not isinstance(rule, dict):
            return "Each condition must be an object"
        if rule.get("field") not in ALLOWED_FIELDS:
            return "Unsupported condition field"
        if rule.get("operator") not in ALLOWED_OPERATORS:
            return "Unsupported condition operator"
        if rule.get("operator") not in {"is_empty", "is_not_empty"} and "value" not in rule:
            return "Condition value is required"

    actions = definition.get("actions")
    if not isinstance(actions, list) or not actions or len(actions) > 20:
        return "Add between 1 and 20 actions"
    seen = set()
    for action in actions:
        if not isinstance(action, dict):
            return "Each action must be an object"
        key = action.get("id")
        if not isinstance(key, str) or not key or len(key) > 100 or key in seen:
            return "Every action needs a unique ID"
        seen.add(key)
        if action.get("type") not in ALLOWED_ACTIONS:
            return "Unsupported action type"
        config = action.get("config", {})
        if not isinstance(config, dict):
            return "Action config must be an object"
        recipient = config.get("recipient")
        if recipient is not None and recipient not in {
            "customer", "business_owner", "business_managers"
        }:
            return "Unsupported notification recipient"
        message = config.get("message")
        if message is not None and (not isinstance(message, str) or len(message) > 1000):
            return "Action message must be 1000 characters or fewer"
    return None


def copy_definition(definition):
    return copy.deepcopy(definition)
