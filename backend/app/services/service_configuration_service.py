
import re
from app.extensions import db
from app.models import (
    BusinessServiceCategory,
    BusinessCustomFieldDefinition,
)


FIELD_TYPES = {
    "text",
    "number",
    "dropdown",
    "multi_select",
    "checkbox",
    "date",
    "textarea",
}


def serialize_category(category):
    return {
        "id": str(category.id),
        "name": category.name,
        "description": category.description,
        "is_active": category.is_active,
        "created_at": (
            category.created_at.isoformat()
            if category.created_at else None
        ),
    }


def serialize_field(field):
    return {
        "id": str(field.id),
        "category_id": (
            str(field.category_id) if field.category_id else None
        ),
        "field_key": field.field_key,
        "field_label": field.field_label,
        "field_type": field.field_type,
        "options": field.options or [],
        "is_required": field.is_required,
        "is_active": field.is_active,
        "sort_order": field.sort_order,
    }


def validate_category_data(data, partial=False):
    if not isinstance(data, dict):
        raise ValueError("Request body must be a JSON object")

    name = data.get("name")

    if not partial or "name" in data:
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Category name is required")

        if len(name.strip()) > 100:
            raise ValueError("Category name cannot exceed 100 characters")

    description = data.get("description")

    if description is not None and not isinstance(description, str):
        raise ValueError("Description must be text")

    if description and len(description) > 5000:
        raise ValueError("Description is too long")


def validate_field_data(data, partial=False):
    if not isinstance(data, dict):
        raise ValueError("Request body must be a JSON object")

    required_fields = [
        "field_label",
        "field_type",
    ]

    for key in required_fields:
        if not partial or key in data:
            value = data.get(key)

            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{key} is required")

    field_type = data.get("field_type")

    if field_type is not None and field_type not in FIELD_TYPES:
        raise ValueError(
            "Invalid field type. Allowed: "
            + ", ".join(sorted(FIELD_TYPES))
        )

    options = data.get("options")

    if options is not None:
        if not isinstance(options, list):
            raise ValueError("Options must be an array")

        if not all(
            isinstance(option, str) and option.strip()
            for option in options
        ):
            raise ValueError("Every option must be non-empty text")

        if len(options) > 100:
            raise ValueError("A field cannot have more than 100 options")

    effective_type = field_type

    if partial and effective_type is None:
        effective_type = None

    if effective_type in {"dropdown", "multi_select"}:
        if not options:
            raise ValueError(
                "Dropdown and multi-select fields require options"
            )

    if "field_label" in data:
        if len(data["field_label"].strip()) > 120:
            raise ValueError("Field label cannot exceed 120 characters")

    if "is_required" in data and not isinstance(data["is_required"], bool):
        raise ValueError("is_required must be true or false")

    if "is_active" in data and not isinstance(data["is_active"], bool):
        raise ValueError("is_active must be true or false")

    if "sort_order" in data:
        if (
            not isinstance(data["sort_order"], int)
            or isinstance(data["sort_order"], bool)
            or data["sort_order"] < 0
        ):
            raise ValueError("sort_order must be a non-negative integer")


def generate_field_key(label):
    key = re.sub(r"[^a-zA-Z0-9]+", "_", label.strip().lower())
    key = key.strip("_")

    if not key:
        raise ValueError("Unable to generate a field key")

    if len(key) > 80:
        key = key[:80].rstrip("_")

    return key


def get_business_categories(business_id, include_inactive=False):
    query = BusinessServiceCategory.query.filter_by(
        business_id=business_id
    )

    if not include_inactive:
        query = query.filter_by(is_active=True)

    categories = query.order_by(
        BusinessServiceCategory.name.asc()
    ).all()

    return [serialize_category(item) for item in categories]


def create_business_category(business_id, data):
    validate_category_data(data)

    category = BusinessServiceCategory(
        business_id=business_id,
        name=data["name"].strip(),
        description=(
            data.get("description", "").strip() or None
            if data.get("description") is not None
            else None
        ),
        is_active=True,
    )

    db.session.add(category)
    db.session.commit()

    return serialize_category(category)


def update_business_category(business_id, category_id, data):
    validate_category_data(data, partial=True)

    category = BusinessServiceCategory.query.filter_by(
        id=category_id,
        business_id=business_id,
    ).first()

    if not category:
        raise LookupError("Service category not found")

    if "name" in data:
        category.name = data["name"].strip()

    if "description" in data:
        category.description = (
            data["description"].strip() or None
            if data["description"] is not None
            else None
        )

    if "is_active" in data:
        if not isinstance(data["is_active"], bool):
            raise ValueError("is_active must be true or false")
        category.is_active = data["is_active"]

    db.session.commit()
    return serialize_category(category)


def get_business_fields(
    business_id,
    category_id=None,
    include_inactive=False,
):
    query = BusinessCustomFieldDefinition.query.filter_by(
        business_id=business_id
    )

    if category_id:
        query = query.filter_by(category_id=category_id)

    if not include_inactive:
        query = query.filter_by(is_active=True)

    fields = query.order_by(
        BusinessCustomFieldDefinition.sort_order.asc(),
        BusinessCustomFieldDefinition.field_label.asc(),
    ).all()

    return [serialize_field(item) for item in fields]


def create_business_field(business_id, data):
    validate_field_data(data)

    category_id = data.get("category_id")

    if category_id:
        category = BusinessServiceCategory.query.filter_by(
            id=category_id,
            business_id=business_id,
            is_active=True,
        ).first()

        if not category:
            raise ValueError("Invalid service category")

    label = data["field_label"].strip()
    field_key = data.get("field_key")

    if field_key is None:
        field_key = generate_field_key(label)

    if not isinstance(field_key, str):
        raise ValueError("field_key must be text")

    field_key = field_key.strip().lower()

    if not re.fullmatch(r"[a-z0-9_]{1,80}", field_key):
        raise ValueError(
            "field_key may contain only letters, numbers and underscores"
        )

    duplicate = BusinessCustomFieldDefinition.query.filter_by(
        business_id=business_id,
        field_key=field_key,
    ).first()

    if duplicate:
        raise ValueError("This field key already exists")

    field = BusinessCustomFieldDefinition(
        business_id=business_id,
        category_id=category_id,
        field_key=field_key,
        field_label=label,
        field_type=data["field_type"],
        options=data.get("options", []),
        is_required=data.get("is_required", False),
        is_active=True,
        sort_order=data.get("sort_order", 0),
    )

    db.session.add(field)
    db.session.commit()

    return serialize_field(field)


def update_business_field(business_id, field_id, data):
    validate_field_data(data, partial=True)

    field = BusinessCustomFieldDefinition.query.filter_by(
        id=field_id,
        business_id=business_id,
    ).first()

    if not field:
        raise LookupError("Custom field not found")

    if "category_id" in data:
        category_id = data["category_id"]

        if category_id:
            category = BusinessServiceCategory.query.filter_by(
                id=category_id,
                business_id=business_id,
                is_active=True,
            ).first()

            if not category:
                raise ValueError("Invalid service category")

        field.category_id = category_id

    if "field_label" in data:
        field.field_label = data["field_label"].strip()

    if "field_type" in data:
        field.field_type = data["field_type"]

    if "options" in data:
        field.options = data["options"]

    if field.field_type in {"dropdown", "multi_select"}:
        if not field.options:
            raise ValueError(
                "Dropdown and multi-select fields require options"
            )

    if "is_required" in data:
        field.is_required = data["is_required"]

    if "is_active" in data:
        field.is_active = data["is_active"]

    if "sort_order" in data:
        field.sort_order = data["sort_order"]

    db.session.commit()
    return serialize_field(field)
