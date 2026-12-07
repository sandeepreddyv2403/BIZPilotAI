
from flask import Blueprint, request, jsonify, g, current_app
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.middleware.auth_required import business_required

from app.services.service_configuration_service import (
    get_business_categories,
    create_business_category,
    update_business_category,
    get_business_fields,
    create_business_field,
    update_business_field,
)

service_configuration_bp = Blueprint(
    "service_configuration",
    __name__,
    url_prefix="/api/v1/service-configuration",
)


def get_business_id():
    return g.current_business.id


def handle_error(error):
    db.session.rollback()

    if isinstance(error, ValueError):
        return jsonify({
            "success": False,
            "message": str(error),
        }), 400

    if isinstance(error, LookupError):
        return jsonify({
            "success": False,
            "message": str(error),
        }), 404

    if isinstance(error, IntegrityError):
        return jsonify({
            "success": False,
            "message": "A record with these details already exists",
        }), 409

    current_app.logger.exception(
        "Service configuration operation failed"
    )

    return jsonify({
        "success": False,
        "message": "Unable to process service configuration",
    }), 500


@service_configuration_bp.route("/categories", methods=["GET"])
@business_required(allowed_roles=["owner", "manager"])
def list_categories():
    try:
        include_inactive = (
            request.args.get("include_inactive", "false").lower() == "true"
        )

        categories = get_business_categories(
            get_business_id(),
            include_inactive=include_inactive,
        )

        return jsonify({
            "success": True,
            "data": categories,
        }), 200

    except Exception as error:
        return handle_error(error)


@service_configuration_bp.route("/categories", methods=["POST"])
@business_required(allowed_roles=["owner", "manager"])
def add_category():
    try:
        data = request.get_json(silent=True) or {}

        category = create_business_category(
            get_business_id(),
            data,
        )

        return jsonify({
            "success": True,
            "message": "Service category created",
            "data": category,
        }), 201

    except Exception as error:
        return handle_error(error)


@service_configuration_bp.route(
    "/categories/<uuid:category_id>",
    methods=["PATCH"],
)
@business_required(allowed_roles=["owner", "manager"])
def edit_category(category_id):
    try:
        data = request.get_json(silent=True) or {}

        category = update_business_category(
            get_business_id(),
            category_id,
            data,
        )

        return jsonify({
            "success": True,
            "message": "Service category updated",
            "data": category,
        }), 200

    except Exception as error:
        return handle_error(error)


@service_configuration_bp.route("/fields", methods=["GET"])
@business_required(allowed_roles=["owner", "manager"])
def list_custom_fields():
    try:
        category_id = request.args.get("category_id")

        if category_id:
            import uuid
            try:
                category_id = uuid.UUID(category_id)
            except ValueError:
                return jsonify({
                    "success": False,
                    "message": "Invalid category ID",
                }), 400

        include_inactive = (
            request.args.get("include_inactive", "false").lower() == "true"
        )

        fields = get_business_fields(
            get_business_id(),
            category_id=category_id,
            include_inactive=include_inactive,
        )

        return jsonify({
            "success": True,
            "data": fields,
        }), 200

    except Exception as error:
        return handle_error(error)


@service_configuration_bp.route("/fields", methods=["POST"])
@business_required(allowed_roles=["owner", "manager"])
def add_custom_field():
    try:
        data = request.get_json(silent=True) or {}

        field = create_business_field(
            get_business_id(),
            data,
        )

        return jsonify({
            "success": True,
            "message": "Custom field created",
            "data": field,
        }), 201

    except Exception as error:
        return handle_error(error)


@service_configuration_bp.route(
    "/fields/<uuid:field_id>",
    methods=["PATCH"],
)
@business_required(allowed_roles=["owner", "manager"])
def edit_custom_field(field_id):
    try:
        data = request.get_json(silent=True) or {}

        field = update_business_field(
            get_business_id(),
            field_id,
            data,
        )

        return jsonify({
            "success": True,
            "message": "Custom field updated",
            "data": field,
        }), 200

    except Exception as error:
        return handle_error(error)
