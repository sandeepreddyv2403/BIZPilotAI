import uuid
from app.extensions import db
from app.models.automation import (
    AutomationWorkflow, AutomationAuditLog, AutomationTemplate,
)
from app.services.automation.validation import validate_definition, copy_definition
from app.services.automation.templates import ensure_builtin_templates


def workflow_dict(row):
    return {
        "id": str(row.id),
        "business_id": str(row.business_id),
        "template_id": row.template_id,
        "name": row.name,
        "description": row.description,
        "source_type": row.source_type,
        "trigger_type": row.trigger_type,
        "workflow_definition": row.workflow_definition,
        "status": row.status,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


def get_workflow(workflow_id, business):
    try:
        parsed = uuid.UUID(str(workflow_id))
    except (ValueError, TypeError, AttributeError):
        return None
    return AutomationWorkflow.query.filter_by(
        id=parsed, business_id=business.id
    ).first()


def create_workflow(data, business, user):
    if not isinstance(data, dict):
        raise ValueError("A JSON object is required")

    template_id = data.get("template_id")
    source_type = "custom"
    if template_id:
        ensure_builtin_templates()
        template = db.session.get(AutomationTemplate, template_id)
        if not template or not template.is_active:
            raise ValueError("Automation template not found")
        definition = copy_definition(template.definition)
        source_type = "template"
        # Optional template configuration is applied only to explicitly
        # supported config keys; arbitrary user-supplied definitions are not accepted.
        config = data.get("configuration", {})
        if not isinstance(config, dict):
            raise ValueError("Template configuration must be an object")
        if template_id == "job_completion_customer_followup":
            delay = config.get("delay_minutes", 60)
            if not isinstance(delay, int) or delay < 0 or delay > 10080:
                raise ValueError("delay_minutes must be between 0 and 10080")
            definition["actions"][0]["config"]["delay_minutes"] = delay
    else:
        definition = data.get("workflow_definition")

    error = validate_definition(definition)
    if error:
        raise ValueError(error)

    name = data.get("name")
    description = data.get("description", "")
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 150:
        raise ValueError("Workflow name is required and must be 150 characters or fewer")
    if not isinstance(description, str) or len(description) > 3000:
        raise ValueError("Description must be 3000 characters or fewer")

    row = AutomationWorkflow(
        business_id=business.id,
        template_id=template_id,
        name=name.strip(),
        description=description.strip(),
        source_type=source_type,
        trigger_type=definition["trigger"]["type"],
        workflow_definition=definition,
        status="draft",
        created_by=user.id,
    )
    db.session.add(row)
    db.session.flush()
    db.session.add(AutomationAuditLog(
        business_id=business.id,
        workflow_id=row.id,
        actor_user_id=user.id,
        action="created",
        details={"source_type": source_type, "template_id": template_id},
    ))
    db.session.commit()
    return row


def update_workflow(row, data, business, user):
    if not isinstance(data, dict):
        raise ValueError("A JSON object is required")
    name = data.get("name", row.name)
    description = data.get("description", row.description)
    definition = data.get("workflow_definition", row.workflow_definition)
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 150:
        raise ValueError("Workflow name is required and must be 150 characters or fewer")
    if not isinstance(description, str) or len(description) > 3000:
        raise ValueError("Description must be 3000 characters or fewer")
    error = validate_definition(definition)
    if error:
        raise ValueError(error)
    row.name = name.strip()
    row.description = description.strip()
    row.workflow_definition = definition
    row.trigger_type = definition["trigger"]["type"]
    row.updated_by = user.id
    db.session.add(AutomationAuditLog(
        business_id=business.id, workflow_id=row.id,
        actor_user_id=user.id, action="updated",
        details={"name": row.name},
    ))
    db.session.commit()
    return row


def set_workflow_status(row, status, business, user):
    if status not in {"active", "paused"}:
        raise ValueError("Invalid workflow status")
    row.status = status
    row.updated_by = user.id
    db.session.add(AutomationAuditLog(
        business_id=business.id, workflow_id=row.id,
        actor_user_id=user.id, action=status,
        details={},
    ))
    db.session.commit()
    return row
