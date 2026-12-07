
from datetime import date
import math

from app.extensions import db
from app.models import (
    BusinessCustomFieldDefinition,
    BusinessServiceCategory,
    ServiceJobCustomFieldValue,
)


def validate_field_value(field, value):
    """Validate one value against its configured field definition."""

    if value is None:
        if field.is_required:
            raise ValueError(f"{field.field_label} is required")
        return

    field_type = field.field_type
    options = field.options or []

    if field_type in {"text", "textarea"}:
        if not isinstance(value, str):
            raise ValueError(f"{field.field_label} must be text")

        if field_type == "text" and len(value) > 500:
            raise ValueError(f"{field.field_label} is too long")

        if field_type == "textarea" and len(value) > 10000:
            raise ValueError(f"{field.field_label} is too long")

    elif field_type == "number":
        if (
            not isinstance(value, (int, float))
            or isinstance(value, bool)
            or not math.isfinite(value)
        ):
            raise ValueError(f"{field.field_label} must be a valid number")

    elif field_type == "dropdown":
        if not isinstance(value, str) or value not in options:
            raise ValueError(
                f"Select a valid option for {field.field_label}"
            )

    elif field_type == "multi_select":
        if (
            not isinstance(value, list)
            or not all(
                isinstance(item, str) and item in options
                for item in value
            )
        ):
            raise ValueError(
                f"Select valid options for {field.field_label}"
            )

        if len(value) != len(set(value)):
            raise ValueError(
                f"Duplicate options are not allowed for {field.field_label}"
            )

    elif field_type == "checkbox":
        if not isinstance(value, bool):
            raise ValueError(
                f"{field.field_label} must be true or false"
            )

    elif field_type == "date":
        if not isinstance(value, str):
            raise ValueError(f"{field.field_label} must be a date")

        try:
            date.fromisoformat(value)
        except ValueError:
            raise ValueError(
                f"{field.field_label} must use YYYY-MM-DD format"
            )


def get_applicable_fields(business_id, category_id):
    """Return active global fields and fields for this job's category."""

    if category_id:
        category = BusinessServiceCategory.query.filter_by(
            id=category_id,
            business_id=business_id,
            is_active=True,
        ).first()

        if not category:
            raise ValueError("Invalid or inactive service category")

    query = BusinessCustomFieldDefinition.query.filter_by(
        business_id=business_id,
        is_active=True,
    )

    if category_id:
        query = query.filter(
            db.or_(
                BusinessCustomFieldDefinition.category_id.is_(None),
                BusinessCustomFieldDefinition.category_id == category_id,
            )
        )
    else:
        query = query.filter(
            BusinessCustomFieldDefinition.category_id.is_(None)
        )

    return query.order_by(
        BusinessCustomFieldDefinition.sort_order.asc()
    ).all()


def save_service_job_custom_fields(
    service_job,
    incoming_values=None,
):
    """
    Validate and save custom values for an existing service job.

    Call after the job has been added and flushed.
    This function does not commit; the calling service owns the transaction.
    """

    if incoming_values is None:
        incoming_values = {}

    if not isinstance(incoming_values, dict):
        raise ValueError("custom_field_values must be a JSON object")

    business_id = service_job.business_id
    category_id = service_job.service_category_id

    applicable_fields = get_applicable_fields(
        business_id,
        category_id,
    )

    fields_by_key = {
        field.field_key: field
        for field in applicable_fields
    }

    unknown_keys = set(incoming_values.keys()) - set(fields_by_key.keys())

    if unknown_keys:
        raise ValueError(
            "Unknown or unavailable custom fields: "
            + ", ".join(sorted(unknown_keys))
        )

    existing_values = ServiceJobCustomFieldValue.query.filter_by(
        business_id=business_id,
        service_job_id=service_job.id,
    ).all()

    existing_by_field_id = {
        str(item.field_definition_id): item
        for item in existing_values
    }

    applicable_field_ids = {
        str(field.id)
        for field in applicable_fields
    }

    # Remove values for fields that are no longer applicable,
    # for example, when a job changes category.
    for existing in existing_values:
        if str(existing.field_definition_id) not in applicable_field_ids:
            db.session.delete(existing)

    # Validate supplied values first.
    for field_key, value in incoming_values.items():
        field = fields_by_key[field_key]
        validate_field_value(field, value)

    # Ensure all required fields have a value, considering both
    # existing saved values and values supplied in this request.
    for field in applicable_fields:
        if not field.is_required:
            continue

        if field.field_key in incoming_values:
            value = incoming_values[field.field_key]
        else:
            existing = existing_by_field_id.get(str(field.id))
            value = existing.value if existing else None

        if value is None or value == "":
            raise ValueError(f"{field.field_label} is required")

    # Save only fields explicitly supplied in this request.
    for field_key, value in incoming_values.items():
        field = fields_by_key[field_key]
        existing = existing_by_field_id.get(str(field.id))

        if existing:
            existing.value = value
        else:
            db.session.add(
                ServiceJobCustomFieldValue(
                    business_id=business_id,
                    service_job_id=service_job.id,
                    field_definition_id=field.id,
                    value=value,
                )
            )

    db.session.flush()


def get_service_job_custom_field_values(service_job):
    """Return saved custom values using their field keys."""

    values = ServiceJobCustomFieldValue.query.filter_by(
        business_id=service_job.business_id,
        service_job_id=service_job.id,
    ).all()

    result = {}

    for item in values:
        field = item.field_definition

        if field and field.business_id == service_job.business_id:
            result[field.field_key] = item.value

    return result
