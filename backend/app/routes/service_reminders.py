import uuid
from datetime import datetime, timezone, timedelta
from sqlalchemy import func
from flask import Blueprint, request, jsonify, g
from app.extensions import db
from app.middleware.auth_required import business_required
from app.models.customer import Customer
from app.models.service_job import ServiceJob
from app.models.service_reminder import ServiceReminder

service_reminders_bp = Blueprint("service_reminders", __name__)


def _uuid(value):
    try: return uuid.UUID(str(value))
    except (ValueError, TypeError, AttributeError): return None


def _serialize(row):
    now = datetime.now(timezone.utc)
    due = row.due_at
    if due.tzinfo is None: due = due.replace(tzinfo=timezone.utc)
    return {
        "id": str(row.id), "customer_id": str(row.customer_id),
        "customer_name": row.customer.customer_name if row.customer else "Customer",
        "customer_email": row.customer.email if row.customer else None,
        "service_job_id": str(row.service_job_id) if row.service_job_id else None,
        "job_number": row.service_job.job_number if row.service_job else None,
        "title": row.title, "note": row.note, "due_at": row.due_at.isoformat(),
        "status": row.status, "is_overdue": row.status == "scheduled" and due < now,
        "email_status": row.email_status,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "completed_at": row.completed_at.isoformat() if row.completed_at else None,
    }


def _error(message, code):
    return jsonify({"success": False, "message": message}), code


@service_reminders_bp.get("/insights")
@business_required(allowed_roles=["owner", "manager"])
def reminder_insights():
    business_id = g.current_business.id
    cutoff = datetime.now(timezone.utc) - timedelta(days=60)
    grouped = (db.session.query(
        Customer.id, Customer.customer_name, Customer.email,
        func.count(ServiceJob.id).label("job_count"),
        func.max(ServiceJob.created_at).label("last_job_at"),
    ).join(ServiceJob, ServiceJob.customer_id == Customer.id)
      .filter(Customer.business_id == business_id, ServiceJob.business_id == business_id)
      .group_by(Customer.id, Customer.customer_name, Customer.email).all())
    repeat = [row for row in grouped if row.job_count >= 2]
    inactive = [row for row in grouped if row.last_job_at and row.last_job_at < cutoff]
    overdue = ServiceReminder.query.filter_by(business_id=business_id, status="scheduled").filter(ServiceReminder.due_at < datetime.now(timezone.utc)).count()
    return jsonify({"success": True, "data": {
        "repeat_customer_count": len(repeat),
        "customers_to_reengage_count": len(inactive),
        "overdue_reminder_count": overdue,
        "repeat_customers": [{"customer_id": str(r.id), "customer_name": r.customer_name, "job_count": int(r.job_count), "last_job_at": r.last_job_at.isoformat() if r.last_job_at else None} for r in repeat[:10]],
        "customers_to_reengage": [{"customer_id": str(r.id), "customer_name": r.customer_name, "job_count": int(r.job_count), "last_job_at": r.last_job_at.isoformat() if r.last_job_at else None} for r in inactive[:10]],
    }}), 200


@service_reminders_bp.get("")
@business_required(allowed_roles=["owner", "manager"])
def list_reminders():
    query = ServiceReminder.query.filter_by(business_id=g.current_business.id)
    status = request.args.get("status", "all")
    if status in {"scheduled", "completed", "cancelled"}:
        query = query.filter(ServiceReminder.status == status)
    elif status != "all":
        return _error("Invalid reminder status", 400)
    rows = query.order_by(ServiceReminder.due_at.asc()).limit(200).all()
    return jsonify({"success": True, "data": [_serialize(row) for row in rows]}), 200


@service_reminders_bp.post("")
@business_required(allowed_roles=["owner", "manager"])
def create_reminder():
    data = request.get_json(silent=True) or {}
    customer_id = _uuid(data.get("customer_id"))
    if not customer_id: return _error("Valid customer_id is required", 400)
    customer = Customer.query.filter_by(id=customer_id, business_id=g.current_business.id, is_active=True).first()
    if not customer: return _error("Customer not found in this business", 404)
    title = data.get("title")
    if not isinstance(title, str) or not title.strip() or len(title.strip()) > 180:
        return _error("Reminder title is required (max 180 characters)", 400)
    try:
        due_at = datetime.fromisoformat(str(data.get("due_at", "")).replace("Z", "+00:00"))
        if due_at.tzinfo is None: due_at = due_at.replace(tzinfo=timezone.utc)
    except (ValueError, TypeError):
        return _error("A valid due_at ISO date/time is required", 400)
    job_id = _uuid(data.get("service_job_id")) if data.get("service_job_id") else None
    if data.get("service_job_id") and not job_id: return _error("Invalid service_job_id", 400)
    if job_id and not ServiceJob.query.filter_by(id=job_id, business_id=g.current_business.id, customer_id=customer.id).first():
        return _error("Service job does not belong to this customer", 400)
    note = data.get("note")
    if note is not None and not isinstance(note, str): return _error("note must be text", 400)
    row = ServiceReminder(business_id=g.current_business.id, customer_id=customer.id, service_job_id=job_id,
        created_by=g.current_user.id, title=title.strip(), note=(note or "").strip() or None, due_at=due_at)
    db.session.add(row); db.session.commit()
    return jsonify({"success": True, "data": _serialize(row)}), 201


@service_reminders_bp.patch("/<reminder_id>")
@business_required(allowed_roles=["owner", "manager"])
def update_reminder(reminder_id):
    parsed = _uuid(reminder_id)
    if not parsed: return _error("Invalid reminder ID", 400)
    row = ServiceReminder.query.filter_by(id=parsed, business_id=g.current_business.id).first()
    if not row: return _error("Reminder not found", 404)
    data = request.get_json(silent=True) or {}
    action = data.get("action")
    if action == "complete":
        if row.status != "scheduled": return _error("Only scheduled reminders can be completed", 409)
        row.status = "completed"; row.completed_at = datetime.now(timezone.utc)
    elif action == "cancel":
        if row.status != "scheduled": return _error("Only scheduled reminders can be cancelled", 409)
        row.status = "cancelled"
    elif action == "reschedule":
        if row.status != "scheduled": return _error("Only scheduled reminders can be rescheduled", 409)
        if row.email_status in {"queued", "sent"}: return _error("This reminder email is already queued or sent and cannot be rescheduled", 409)
        try:
            due = datetime.fromisoformat(str(data.get("due_at", "")).replace("Z", "+00:00"))
            if due.tzinfo is None: due = due.replace(tzinfo=timezone.utc)
        except (ValueError, TypeError): return _error("A valid due_at ISO date/time is required", 400)
        row.due_at = due
        # A rescheduled reminder gets a fresh email attempt only if it has not already been sent.
        if row.email_status in {"pending", "failed"}: row.email_status = "pending"
    else:
        return _error("action must be complete, cancel or reschedule", 400)
    db.session.commit()
    return jsonify({"success": True, "data": _serialize(row)}), 200
