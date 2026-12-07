from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from app.extensions import db
from app.models.service_job import ServiceJob
from app.models.service_job_cost_entry import ServiceJobCostEntry

CATEGORIES = {"parts", "labour", "other"}
CENT = Decimal("0.01")


def money(value, field, allow_zero=True):
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError(f"{field} must be a valid amount")
    if not amount.is_finite() or amount < 0 or (not allow_zero and amount == 0):
        raise ValueError(f"{field} must be {'greater than 0' if not allow_zero else '0 or greater'}")
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def get_job_for_business(job_id, business_id):
    job = ServiceJob.query.filter_by(id=job_id, business_id=business_id).first()
    if not job:
        raise LookupError("Service job not found")
    return job


def serialize_entry(entry):
    return {
        "id": str(entry.id), "category": entry.category,
        "description": entry.description, "quantity": str(entry.quantity),
        "unit_cost": str(entry.unit_cost), "total_cost": str(entry.total_cost),
        "notes": entry.notes, "created_by": str(entry.created_by),
        "updated_by": str(entry.updated_by) if entry.updated_by else None,
        "created_at": entry.created_at.isoformat() if entry.created_at else None,
        "updated_at": entry.updated_at.isoformat() if entry.updated_at else None,
    }


def summary_for_job(job, entries):
    totals = {key: Decimal("0.00") for key in CATEGORIES}
    for item in entries:
        totals[item.category] += Decimal(item.total_cost)
    total_expenses = sum(totals.values(), Decimal("0.00"))
    estimated = Decimal(job.estimated_cost or 0)
    final = Decimal(job.final_cost or 0)
    advance = Decimal(job.advance_amount or 0)
    revenue = final if final > 0 else estimated
    return {
        "estimated_cost": str(estimated), "final_cost": str(final),
        "advance_amount": str(advance), "revenue_basis": "final_cost" if final > 0 else "estimated_cost",
        "parts_cost": str(totals["parts"]), "labour_cost": str(totals["labour"]),
        "other_cost": str(totals["other"]), "total_expenses": str(total_expenses),
        "projected_profit": str((revenue - total_expenses).quantize(CENT)),
        "balance_due": str(max(Decimal("0.00"), final - advance).quantize(CENT)),
    }


def list_job_costs(job_id, business_id):
    job = get_job_for_business(job_id, business_id)
    entries = ServiceJobCostEntry.query.filter_by(business_id=business_id, service_job_id=job.id).order_by(ServiceJobCostEntry.created_at.desc()).all()
    return {"entries": [serialize_entry(x) for x in entries], "summary": summary_for_job(job, entries)}


def create_job_cost(job_id, business_id, user, data):
    job = get_job_for_business(job_id, business_id)
    category = data.get("category")
    if category not in CATEGORIES:
        raise ValueError("Category must be parts, labour, or other")
    description = data.get("description")
    if not isinstance(description, str) or not description.strip() or len(description.strip()) > 240:
        raise ValueError("Description is required and must be 240 characters or fewer")
    quantity = money(data.get("quantity", 1), "Quantity", allow_zero=False)
    unit_cost = money(data.get("unit_cost"), "Unit cost")
    notes = data.get("notes")
    if notes is not None and (not isinstance(notes, str) or len(notes) > 1000):
        raise ValueError("Notes must be 1000 characters or fewer")
    total = (quantity * unit_cost).quantize(CENT, rounding=ROUND_HALF_UP)
    entry = ServiceJobCostEntry(business_id=business_id, service_job_id=job.id, category=category,
        description=description.strip(), quantity=quantity, unit_cost=unit_cost, total_cost=total,
        notes=notes.strip() if notes and notes.strip() else None, created_by=user.id)
    db.session.add(entry)
    db.session.commit()
    return list_job_costs(job.id, business_id)


def update_job_cost(job_id, entry_id, business_id, user, data):
    job = get_job_for_business(job_id, business_id)
    entry = ServiceJobCostEntry.query.filter_by(id=entry_id, business_id=business_id, service_job_id=job.id).first()
    if not entry:
        raise LookupError("Cost entry not found")
    category = data.get("category", entry.category)
    if category not in CATEGORIES:
        raise ValueError("Category must be parts, labour, or other")
    description = data.get("description", entry.description)
    if not isinstance(description, str) or not description.strip() or len(description.strip()) > 240:
        raise ValueError("Description is required and must be 240 characters or fewer")
    quantity = money(data.get("quantity", entry.quantity), "Quantity", allow_zero=False)
    unit_cost = money(data.get("unit_cost", entry.unit_cost), "Unit cost")
    notes = data.get("notes", entry.notes)
    if notes is not None and (not isinstance(notes, str) or len(notes) > 1000):
        raise ValueError("Notes must be 1000 characters or fewer")
    entry.category, entry.description = category, description.strip()
    entry.quantity, entry.unit_cost = quantity, unit_cost
    entry.total_cost = (quantity * unit_cost).quantize(CENT, rounding=ROUND_HALF_UP)
    entry.notes = notes.strip() if notes and notes.strip() else None
    entry.updated_by = user.id
    db.session.commit()
    return list_job_costs(job.id, business_id)


def delete_job_cost(job_id, entry_id, business_id):
    job = get_job_for_business(job_id, business_id)
    entry = ServiceJobCostEntry.query.filter_by(id=entry_id, business_id=business_id, service_job_id=job.id).first()
    if not entry:
        raise LookupError("Cost entry not found")
    db.session.delete(entry)
    db.session.commit()
    return list_job_costs(job.id, business_id)
