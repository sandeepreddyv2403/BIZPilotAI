
import uuid

from flask import Blueprint, request, jsonify, g
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.middleware.auth_required import business_required

from app.models.customer_communication import (
    CustomerMessageTemplate,
    CustomerCommunicationLog,
)

from app.services.automation.validation import ALLOWED_TRIGGERS


customer_communications_bp = Blueprint(
    "customer_communications",
    __name__,
)


SUPPORTED_CHANNELS = {"email", "whatsapp", "sms"}


def _parse_uuid(value):
    try:
        return uuid.UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        return None


def _error(message, status):
    return jsonify({
        "success": False,
        "message": message,
    }), status


def _serialize_template(row):
    return {
        "id": str(row.id),
        "name": row.name,
        "event_type": row.event_type,
        "channel": row.channel,
        "language": row.language,
        "subject_template": row.subject_template,
        "body_template": row.body_template,
        "is_active": row.is_active,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


def _serialize_communication(row, include_body=False):
    result = {
        "id": str(row.id),
        "customer_id": str(row.customer_id),
        "service_job_id": str(row.service_job_id) if row.service_job_id else None,
        "template_id": str(row.template_id) if row.template_id else None,
        "event_type": row.event_type,
        "channel": row.channel,
        "recipient": row.recipient,
        "subject": row.subject,
        "status": row.status,
        "provider_name": row.provider_name,
        "provider_message_id": row.provider_message_id,
        "attempt_count": row.attempt_count,
        "last_error": row.last_error,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "sent_at": row.sent_at.isoformat() if row.sent_at else None,
        "delivered_at": row.delivered_at.isoformat() if row.delivered_at else None,
        "next_attempt_at": (
            row.next_attempt_at.isoformat()
            if row.next_attempt_at else None
        ),
    }

    if include_body:
        result["message_body"] = row.message_body
        result["provider_response"] = row.provider_response

    return result


def _json_body():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else None


def _validate_template_data(data, existing=None):
    values = {
        "name": data.get("name", existing.name if existing else None),
        "event_type": data.get(
            "event_type",
            existing.event_type if existing else None,
        ),
        "channel": data.get(
            "channel",
            existing.channel if existing else "email",
        ),
        "language": data.get(
            "language",
            existing.language if existing else "en",
        ),
        "subject_template": data.get(
            "subject_template",
            existing.subject_template if existing else None,
        ),
        "body_template": data.get(
            "body_template",
            existing.body_template if existing else None,
        ),
        "is_active": data.get(
            "is_active",
            existing.is_active if existing else True,
        ),
    }

    values["name"] = (
        values["name"].strip()
        if isinstance(values["name"], str)
        else ""
    )

    if not values["name"] or len(values["name"]) > 150:
        raise ValueError("Template name is required and must be under 150 characters")

    if values["event_type"] not in ALLOWED_TRIGGERS:
        raise ValueError("Unsupported event type")

    if values["channel"] not in SUPPORTED_CHANNELS:
        raise ValueError("Unsupported communication channel")

    if values["channel"] != "email":
        raise ValueError(
            "Only email templates are enabled currently. "
            "WhatsApp and SMS require consent and provider configuration."
        )

    if not isinstance(values["language"], str) or not values["language"].strip():
        raise ValueError("Template language is required")

    values["language"] = values["language"].strip().lower()

    if len(values["language"]) > 10:
        raise ValueError("Template language must be 10 characters or fewer")

    if values["subject_template"] is not None:
        if not isinstance(values["subject_template"], str):
            raise ValueError("Subject template must be text")

        if len(values["subject_template"]) > 250:
            raise ValueError("Subject template is too long")

    if not isinstance(values["body_template"], str):
        raise ValueError("Message body is required")

    values["body_template"] = values["body_template"].strip()

    if not values["body_template"]:
        raise ValueError("Message body cannot be empty")

    if len(values["body_template"]) > 10000:
        raise ValueError("Message body is too long")

    if not isinstance(values["is_active"], bool):
        raise ValueError("is_active must be true or false")

    return values


# ---------------------------------------------------------
# COMMUNICATION HISTORY
# ---------------------------------------------------------

@customer_communications_bp.get("")
@business_required(allowed_roles=["owner", "manager"])
def list_communications():

    try:
        page = max(1, int(request.args.get("page", 1)))
        per_page = min(
            100,
            max(1, int(request.args.get("per_page", 20))),
        )
    except (TypeError, ValueError):
        return _error("Invalid pagination values", 400)

    query = CustomerCommunicationLog.query.filter_by(
        business_id=g.current_business.id,
    )

    status = request.args.get("status")
    channel = request.args.get("channel")
    customer_id = request.args.get("customer_id")
    service_job_id = request.args.get("service_job_id")
    event_type = request.args.get("event_type")

    if status:
        if status not in {"queued", "sending", "sent", "delivered", "failed"}:
            return _error("Invalid communication status", 400)

        query = query.filter(
            CustomerCommunicationLog.status == status
        )

    if channel:
        if channel not in SUPPORTED_CHANNELS:
            return _error("Invalid communication channel", 400)

        query = query.filter(
            CustomerCommunicationLog.channel == channel
        )

    if customer_id:
        parsed = _parse_uuid(customer_id)

        if not parsed:
            return _error("Invalid customer ID", 400)

        query = query.filter(
            CustomerCommunicationLog.customer_id == parsed
        )

    if service_job_id:
        parsed = _parse_uuid(service_job_id)

        if not parsed:
            return _error("Invalid service job ID", 400)

        query = query.filter(
            CustomerCommunicationLog.service_job_id == parsed
        )

    if event_type:
        query = query.filter(
            CustomerCommunicationLog.event_type == event_type
        )

    pagination = (
        query
        .order_by(CustomerCommunicationLog.created_at.desc())
        .paginate(
            page=page,
            per_page=per_page,
            error_out=False,
        )
    )

    return jsonify({
        "success": True,
        "data": [
            _serialize_communication(row)
            for row in pagination.items
        ],
        "pagination": {
            "page": pagination.page,
            "per_page": pagination.per_page,
            "total": pagination.total,
            "pages": pagination.pages,
            "has_next": pagination.has_next,
            "has_previous": pagination.has_prev,
        },
    }), 200


# ---------------------------------------------------------
# COMMUNICATION DETAILS
# ---------------------------------------------------------

@customer_communications_bp.get("/<communication_id>")
@business_required(allowed_roles=["owner", "manager"])
def get_communication(communication_id):

    parsed_id = _parse_uuid(communication_id)

    if not parsed_id:
        return _error("Invalid communication ID", 400)

    row = CustomerCommunicationLog.query.filter_by(
        id=parsed_id,
        business_id=g.current_business.id,
    ).first()

    if not row:
        return _error("Communication not found", 404)

    return jsonify({
        "success": True,
        "data": _serialize_communication(
            row,
            include_body=True,
        ),
    }), 200


# ---------------------------------------------------------
# RETRY FAILED COMMUNICATION
# ---------------------------------------------------------

@customer_communications_bp.post("/<communication_id>/retry")
@business_required(allowed_roles=["owner", "manager"])
def retry_communication(communication_id):

    parsed_id = _parse_uuid(communication_id)

    if not parsed_id:
        return _error("Invalid communication ID", 400)

    try:
        row = (
            CustomerCommunicationLog.query
            .filter_by(
                id=parsed_id,
                business_id=g.current_business.id,
            )
            .with_for_update()
            .first()
        )

        if not row:
            return _error("Communication not found", 404)

        if row.status != "failed":
            return _error(
                "Only failed communications can be retried",
                409,
            )

        if row.channel != "email":
            return _error(
                "Only email retry is currently supported",
                400,
            )

        row.status = "queued"
        row.attempt_count = 0
        row.sending_at = None
        row.next_attempt_at = None
        row.last_error = None
        row.provider_response = None
        row.provider_message_id = None
        row.sent_at = None
        row.delivered_at = None

        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Communication queued for retry",
            "data": _serialize_communication(row),
        }), 200

    except Exception:
        db.session.rollback()

        customer_communications_bp.logger.exception(
            "Communication retry failed"
        )

        return _error(
            "Unable to retry communication",
            500,
        )


# ---------------------------------------------------------
# LIST MESSAGE TEMPLATES
# ---------------------------------------------------------

@customer_communications_bp.get("/templates")
@business_required(allowed_roles=["owner", "manager"])
def list_templates():

    query = CustomerMessageTemplate.query.filter_by(
        business_id=g.current_business.id,
    )

    if request.args.get("include_inactive", "false").lower() != "true":
        query = query.filter(
            CustomerMessageTemplate.is_active.is_(True)
        )

    rows = query.order_by(
        CustomerMessageTemplate.created_at.desc()
    ).all()

    return jsonify({
        "success": True,
        "data": [_serialize_template(row) for row in rows],
    }), 200


# ---------------------------------------------------------
# CREATE MESSAGE TEMPLATE
# ---------------------------------------------------------

@customer_communications_bp.post("/templates")
@business_required(allowed_roles=["owner", "manager"])
def create_template():

    data = _json_body()

    if data is None:
        return _error("Valid JSON body required", 400)

    try:
        values = _validate_template_data(data)

        row = CustomerMessageTemplate(
            business_id=g.current_business.id,
            created_by=g.current_user.id,
            **values,
        )

        db.session.add(row)
        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Customer message template created",
            "data": _serialize_template(row),
        }), 201

    except ValueError as exc:
        db.session.rollback()
        return _error(str(exc), 400)

    except IntegrityError:
        db.session.rollback()
        return _error("Template conflicts with existing records", 409)

    except Exception:
        db.session.rollback()

        customer_communications_bp.logger.exception(
            "Template creation failed"
        )

        return _error("Unable to create message template", 500)


# ---------------------------------------------------------
# UPDATE MESSAGE TEMPLATE
# ---------------------------------------------------------

@customer_communications_bp.put("/templates/<template_id>")
@business_required(allowed_roles=["owner", "manager"])
def update_template(template_id):

    parsed_id = _parse_uuid(template_id)

    if not parsed_id:
        return _error("Invalid template ID", 400)

    data = _json_body()

    if data is None:
        return _error("Valid JSON body required", 400)

    try:
        row = CustomerMessageTemplate.query.filter_by(
            id=parsed_id,
            business_id=g.current_business.id,
        ).with_for_update().first()

        if not row:
            return _error("Template not found", 404)

        values = _validate_template_data(
            data,
            existing=row,
        )

        for key, value in values.items():
            setattr(row, key, value)

        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Customer message template updated",
            "data": _serialize_template(row),
        }), 200

    except ValueError as exc:
        db.session.rollback()
        return _error(str(exc), 400)

    except IntegrityError:
        db.session.rollback()
        return _error("Template conflicts with existing records", 409)

    except Exception:
        db.session.rollback()

        customer_communications_bp.logger.exception(
            "Template update failed"
        )

        return _error("Unable to update message template", 500)
