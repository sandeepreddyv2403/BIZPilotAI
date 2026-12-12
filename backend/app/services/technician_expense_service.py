from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from app.extensions import db
from app.models import ServiceJob, ServiceJobCostEntry, TechnicianExpenseSubmission
from app.services.automation.event_publisher import publish_automation_event

CATEGORIES = {"parts", "labour", "other"}
CENT = Decimal("0.01")


def _amount(value, field, allow_zero=True):
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError(f"{field} must be a valid number")
    if not amount.is_finite() or amount < 0 or (not allow_zero and amount == 0):
        raise ValueError(f"{field} must be {'greater than zero' if not allow_zero else 'zero or greater'}")
    amount = amount.quantize(CENT, rounding=ROUND_HALF_UP)
    if amount > Decimal("9999999999.99"):
        raise ValueError(f"{field} is too large")
    return amount


def _serialize(row):
    job = row.service_job
    return {
        "id": str(row.id), "business_id": str(row.business_id),
        "service_job_id": str(row.service_job_id),
        "job_number": job.job_number if job else None,
        "device_type": job.device_type if job else None,
        "technician_id": str(row.technician_id),
        "technician_name": row.technician.full_name if row.technician else None,
        "category": row.category, "description": row.description,
        "quantity": str(row.quantity), "unit_cost": str(row.unit_cost),
        "total_cost": str(row.total_cost), "notes": row.notes,
        "receipt_reference": row.receipt_reference, "status": row.status,
        "review_notes": row.review_notes,
        "reviewed_by": str(row.reviewed_by) if row.reviewed_by else None,
        "reviewer_name": row.reviewer.full_name if row.reviewer else None,
        "reviewed_at": row.reviewed_at.isoformat() if row.reviewed_at else None,
        "approved_cost_entry_id": str(row.approved_cost_entry_id) if row.approved_cost_entry_id else None,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


def _expense_event_payload(row, job):
    return {"expense": {
        "id": str(row.id), "service_job_id": str(row.service_job_id),
        "job_number": job.job_number if job else None,
        "technician_id": str(row.technician_id),
        "technician_user_id": str(row.technician_id),
        "technician_name": row.technician.full_name if row.technician else None,
        "category": row.category, "description": row.description,
        "total_cost": str(row.total_cost), "status": row.status,
        "review_notes": row.review_notes,
    }}


def submit_expense(job_id, business, technician, data):
    job = ServiceJob.query.filter_by(
        id=job_id, business_id=business.id, assigned_technician_id=technician.id
    ).first()
    if not job: raise LookupError("Assigned service job not found")
    category = data.get("category")
    if category not in CATEGORIES: raise ValueError("Category must be parts, labour, or other")
    description = data.get("description")
    if not isinstance(description, str) or not description.strip() or len(description.strip()) > 240:
        raise ValueError("Description is required and must be 240 characters or fewer")
    quantity = _amount(data.get("quantity", 1), "Quantity", allow_zero=False)
    unit_cost = _amount(data.get("unit_cost"), "Unit cost")
    total = (quantity * unit_cost).quantize(CENT, rounding=ROUND_HALF_UP)
    if total > Decimal("999999999999.99"): raise ValueError("Total expense is too large")
    notes, receipt = data.get("notes"), data.get("receipt_reference")
    if notes is not None and (not isinstance(notes, str) or len(notes) > 1000):
        raise ValueError("Notes must be 1000 characters or fewer")
    if receipt is not None and (not isinstance(receipt, str) or len(receipt.strip()) > 500):
        raise ValueError("Receipt reference must be 500 characters or fewer")
    row = TechnicianExpenseSubmission(
        business_id=business.id, service_job_id=job.id, technician_id=technician.id,
        category=category, description=description.strip(), quantity=quantity,
        unit_cost=unit_cost, total_cost=total,
        notes=notes.strip() if notes and notes.strip() else None,
        receipt_reference=receipt.strip() if receipt and receipt.strip() else None,
    )
    db.session.add(row)
    db.session.flush()
    publish_automation_event(
        business_id=business.id, event_type="technician_expense.submitted",
        payload=_expense_event_payload(row, job), aggregate_type="technician_expense", aggregate_id=row.id,
    )
    db.session.commit()
    return _serialize(row)


def list_my_submissions(business, technician, status=None):
    query = TechnicianExpenseSubmission.query.filter_by(business_id=business.id, technician_id=technician.id)
    if status in {"pending", "approved", "rejected"}: query = query.filter_by(status=status)
    return [_serialize(row) for row in query.order_by(TechnicianExpenseSubmission.created_at.desc()).all()]


def list_business_submissions(business, status="pending", job_id=None):
    query = TechnicianExpenseSubmission.query.filter_by(business_id=business.id)
    if status in {"pending", "approved", "rejected"}: query = query.filter_by(status=status)
    if job_id: query = query.filter_by(service_job_id=job_id)
    return [_serialize(row) for row in query.order_by(TechnicianExpenseSubmission.created_at.desc()).all()]


def review_submission(submission_id, business, reviewer, decision, review_notes=None):
    row = TechnicianExpenseSubmission.query.filter_by(id=submission_id, business_id=business.id).with_for_update().first()
    if not row: raise LookupError("Expense submission not found")
    if row.status != "pending": raise ValueError(f"This submission has already been {row.status}")
    if decision not in {"approve", "reject"}: raise ValueError("Decision must be approve or reject")
    if review_notes is not None and (not isinstance(review_notes, str) or len(review_notes.strip()) > 1000):
        raise ValueError("Review notes must be 1000 characters or fewer")
    note = review_notes.strip() if review_notes and review_notes.strip() else None
    now = datetime.now(timezone.utc)
    if decision == "approve":
        cost = ServiceJobCostEntry(
            business_id=row.business_id, service_job_id=row.service_job_id, category=row.category,
            description=row.description, quantity=row.quantity, unit_cost=row.unit_cost,
            total_cost=row.total_cost, notes=row.notes, created_by=reviewer.id,
        )
        db.session.add(cost); db.session.flush()
        row.approved_cost_entry_id = cost.id; row.status = "approved"
    else:
        if not note: raise ValueError("A rejection reason is required")
        row.status = "rejected"
    row.review_notes = note; row.reviewed_by = reviewer.id; row.reviewed_at = now
    db.session.flush()
    job = row.service_job
    event_type = "technician_expense.approved" if decision == "approve" else "technician_expense.rejected"
    publish_automation_event(
        business_id=business.id, event_type=event_type,
        payload=_expense_event_payload(row, job), aggregate_type="technician_expense", aggregate_id=row.id,
    )
    db.session.commit()
    return _serialize(row)
