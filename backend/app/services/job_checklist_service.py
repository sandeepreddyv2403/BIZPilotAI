from datetime import datetime, timezone
from app.extensions import db
from app.models import (
    JobChecklistTemplate, JobChecklistTemplateItem, ServiceJobChecklistItem,
)
from app.services.service_job_service import get_service_job


def _clean_text(value, field, required=True, limit=180):
    if not isinstance(value, str):
        if required:
            raise ValueError(f"{field} is required")
        return None
    value = value.strip()
    if required and not value:
        raise ValueError(f"{field} is required")
    if len(value) > limit:
        raise ValueError(f"{field} must be {limit} characters or fewer")
    return value or None


def serialize_template(template):
    return {
        "id": str(template.id),
        "name": template.name,
        "description": template.description,
        "job_category": template.job_category,
        "is_active": template.is_active,
        "items": [{
            "id": str(item.id),
            "title": item.title,
            "instructions": item.instructions,
            "is_required": item.is_required,
            "sort_order": item.sort_order,
        } for item in template.items],
        "created_at": template.created_at.isoformat(),
        "updated_at": template.updated_at.isoformat(),
    }


def serialize_job_checklist(items):
    items = list(items)
    completed = sum(1 for item in items if item.is_completed)
    required = [item for item in items if item.is_required]
    required_completed = sum(1 for item in required if item.is_completed)
    return {
        "items": [{
            "id": str(item.id),
            "title": item.title,
            "instructions": item.instructions,
            "is_required": item.is_required,
            "sort_order": item.sort_order,
            "is_completed": item.is_completed,
            "completion_notes": item.completion_notes,
            "completed_by": str(item.completed_by) if item.completed_by else None,
            "completed_at": item.completed_at.isoformat() if item.completed_at else None,
        } for item in items],
        "summary": {
            "total": len(items),
            "completed": completed,
            "pending": len(items) - completed,
            "required_total": len(required),
            "required_completed": required_completed,
            "required_pending": len(required) - required_completed,
            "completion_percent": round(completed * 100 / len(items)) if items else 0,
            "required_complete": required_completed == len(required),
        },
    }


def list_templates(business, include_inactive=False):
    query = JobChecklistTemplate.query.filter_by(business_id=business.id)
    if not include_inactive:
        query = query.filter_by(is_active=True)
    return [serialize_template(row) for row in query.order_by(JobChecklistTemplate.name.asc()).all()]


def create_template(business, user, data):
    name = _clean_text(data.get("name"), "Template name", True, 120)
    description = _clean_text(data.get("description"), "Description", False, 500)
    category = _clean_text(data.get("job_category"), "Job category", False, 80)
    incoming = data.get("items")
    if not isinstance(incoming, list) or not incoming:
        raise ValueError("Add at least one checklist item")
    if len(incoming) > 100:
        raise ValueError("A checklist can contain at most 100 items")

    if JobChecklistTemplate.query.filter_by(business_id=business.id, name=name).first():
        raise ValueError("A checklist template with this name already exists")

    template = JobChecklistTemplate(
        business_id=business.id, name=name, description=description,
        job_category=category, created_by=user.id,
    )
    db.session.add(template)
    db.session.flush()

    for index, raw in enumerate(incoming):
        if not isinstance(raw, dict):
            raise ValueError("Each checklist item must be an object")
        title = _clean_text(raw.get("title"), "Checklist item title", True, 180)
        instructions = _clean_text(raw.get("instructions"), "Instructions", False, 500)
        template.items.append(JobChecklistTemplateItem(
            title=title,
            instructions=instructions,
            is_required=raw.get("is_required", True) is not False,
            sort_order=index,
        ))
    db.session.commit()
    return serialize_template(template)


def _get_job(job_id, business, user, role):
    job = get_service_job(job_id, business, user, role)
    if not job:
        raise LookupError("Service job not found")
    return job


def get_job_checklist(job_id, business, user, role):
    _get_job(job_id, business, user, role)
    rows = ServiceJobChecklistItem.query.filter_by(
        business_id=business.id, service_job_id=job_id
    ).order_by(ServiceJobChecklistItem.sort_order.asc(), ServiceJobChecklistItem.created_at.asc()).all()
    return serialize_job_checklist(rows)


def attach_template(job_id, template_id, business, user, role):
    if role not in {"owner", "manager"}:
        raise PermissionError("Only owners and managers can attach a checklist")
    job = _get_job(job_id, business, user, role)
    template = JobChecklistTemplate.query.filter_by(
        id=template_id, business_id=business.id, is_active=True
    ).first()
    if not template:
        raise LookupError("Checklist template not found")
    existing = ServiceJobChecklistItem.query.filter_by(
        business_id=business.id, service_job_id=job.id
    ).count()
    if existing:
        raise ValueError("This job already has a checklist. Remove or finish the existing checklist before attaching another.")
    if not template.items:
        raise ValueError("This checklist template has no items")

    for item in template.items:
        db.session.add(ServiceJobChecklistItem(
            business_id=business.id,
            service_job_id=job.id,
            source_template_id=template.id,
            source_template_item_id=item.id,
            title=item.title,
            instructions=item.instructions,
            is_required=item.is_required,
            sort_order=item.sort_order,
        ))
    db.session.commit()
    return get_job_checklist(job.id, business, user, role)


def update_checklist_item(job_id, item_id, business, user, role, data):
    job = _get_job(job_id, business, user, role)
    item = ServiceJobChecklistItem.query.filter_by(
        id=item_id, business_id=business.id, service_job_id=job.id
    ).first()
    if not item:
        raise LookupError("Checklist item not found")

    if role == "technician" and job.assigned_technician_id != user.id:
        raise PermissionError("You can only update checklists for jobs assigned to you")
    if role not in {"owner", "manager", "technician"}:
        raise PermissionError("Insufficient permissions")

    if "is_completed" in data:
        if not isinstance(data["is_completed"], bool):
            raise ValueError("is_completed must be true or false")
        item.is_completed = data["is_completed"]
        item.completed_by = user.id if item.is_completed else None
        item.completed_at = datetime.now(timezone.utc) if item.is_completed else None

    if "completion_notes" in data:
        item.completion_notes = _clean_text(
            data.get("completion_notes"), "Completion notes", False, 1000
        )

    if set(data) - {"is_completed", "completion_notes"}:
        raise ValueError("Only completion status and completion notes can be updated")

    db.session.commit()
    return get_job_checklist(job.id, business, user, role)
