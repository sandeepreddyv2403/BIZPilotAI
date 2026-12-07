
from flask import Blueprint, request, jsonify, g, current_app
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.middleware.auth_required import business_required

from app.services.technician_service import (
    list_business_technicians,
    add_business_technician,
    update_technician_membership,
    add_technician_skills,
    remove_technician_skill,
    get_technician_detail,
)

technicians_bp = Blueprint(
    "technicians",
    __name__,
    url_prefix="/api/v1/technicians",
)


def error_response(error):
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
            "message": "This technician or skill already exists",
        }), 409

    current_app.logger.exception("Technician operation failed")

    return jsonify({
        "success": False,
        "message": "Unable to process technician request",
    }), 500


def current_business():
    return g.current_business


@technicians_bp.route("", methods=["GET"])
@business_required(allowed_roles=["owner", "manager"])
def list_technicians():
    try:
        search = request.args.get("search", "")
        include_inactive = (
            request.args.get("include_inactive", "false").lower() == "true"
        )

        technicians = list_business_technicians(
            current_business(),
            search=search,
            include_inactive=include_inactive,
        )

        return jsonify({
            "success": True,
            "data": technicians,
            "count": len(technicians),
        }), 200

    except Exception as error:
        return error_response(error)


@technicians_bp.route("", methods=["POST"])
@business_required(allowed_roles=["owner", "manager"])
def create_technician_membership():
    try:
        data = request.get_json(silent=True) or {}

        technician = add_business_technician(
            current_business(),
            data,
        )

        return jsonify({
            "success": True,
            "message": "Technician added successfully",
            "data": technician,
        }), 201

    except Exception as error:
        return error_response(error)


@technicians_bp.route("/<uuid:user_id>", methods=["GET"])
@business_required(allowed_roles=["owner", "manager"])
def technician_detail(user_id):
    try:
        technician = get_technician_detail(
            current_business(),
            user_id,
        )

        return jsonify({
            "success": True,
            "data": technician,
        }), 200

    except Exception as error:
        return error_response(error)


@technicians_bp.route("/<uuid:user_id>", methods=["PATCH"])
@business_required(allowed_roles=["owner", "manager"])
def update_technician(user_id):
    try:
        data = request.get_json(silent=True) or {}

        membership = update_technician_membership(
            current_business(),
            user_id,
            data,
        )

        return jsonify({
            "success": True,
            "message": "Technician membership updated",
            "data": {
                "user_id": str(membership.user_id),
                "is_active": membership.is_active,
                "role": membership.role,
            },
        }), 200

    except Exception as error:
        return error_response(error)


@technicians_bp.route("/<uuid:user_id>/skills", methods=["POST"])
@business_required(allowed_roles=["owner", "manager"])
def add_skills(user_id):
    try:
        data = request.get_json(silent=True) or {}

        skills = add_technician_skills(
            current_business(),
            user_id,
            data,
        )

        return jsonify({
            "success": True,
            "message": "Technician skills updated",
            "data": skills,
        }), 200

    except Exception as error:
        return error_response(error)


@technicians_bp.route(
    "/<uuid:user_id>/skills/<uuid:skill_id>",
    methods=["DELETE"],
)
@business_required(allowed_roles=["owner", "manager"])
def delete_skill(user_id, skill_id):
    try:
        remove_technician_skill(
            current_business(),
            user_id,
            skill_id,
        )

        return jsonify({
            "success": True,
            "message": "Technician skill removed",
        }), 200

    except Exception as error:
        return error_response(error)
