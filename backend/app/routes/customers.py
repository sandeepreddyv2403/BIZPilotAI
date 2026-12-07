
import uuid

from flask import Blueprint, request, jsonify, g

from sqlalchemy.exc import IntegrityError

from app.middleware.auth_required import business_required

from app.services.customer_service import (
    create_customer,
    get_customers,
    get_customer_by_id,
    update_customer,
    deactivate_customer,
    serialize_customer
)

customers_bp = Blueprint(
    "customers",
    __name__
)


def parse_customer_id(value):

    try:
        return uuid.UUID(value)
    except (ValueError, TypeError, AttributeError):
        return None


@customers_bp.route("", methods=["POST"])
@business_required(allowed_roles=["owner", "manager"])
def add_customer():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "message": "Valid JSON body required"
        }), 400

    try:

        customer = create_customer(
            data,
            g.current_business,
            g.current_user
        )

        return jsonify({
            "success": True,
            "message": "Customer created successfully",
            "data": serialize_customer(customer)
        }), 201

    except ValueError as error:

        return jsonify({
            "success": False,
            "message": str(error)
        }), 400

    except IntegrityError:

        from app.extensions import db
        db.session.rollback()

        return jsonify({
            "success": False,
            "message": "Customer information conflicts with existing records"
        }), 409

    except Exception:

        from app.extensions import db
        db.session.rollback()

        customers_bp.logger.exception(
            "Customer creation failed"
        )

        return jsonify({
            "success": False,
            "message": "Unable to create customer"
        }), 500


@customers_bp.route("", methods=["GET"])
@business_required(allowed_roles=["owner", "manager"])
def list_customers():

    try:

        search = request.args.get("search", "")

        page = request.args.get("page", "1")

        per_page = request.args.get("per_page", "10")

        status = request.args.get("status", "active")

        try:

            page = int(page)
            per_page = int(per_page)

        except ValueError:

            return jsonify({
                "success": False,
                "message": "Page and per_page must be integers"
            }), 400

        if page < 1 or per_page < 1 or per_page > 100:

            return jsonify({
                "success": False,
                "message": "Invalid pagination values"
            }), 400

        result = get_customers(
            business=g.current_business,
            search=search,
            page=page,
            per_page=per_page,
            status=status
        )

        return jsonify({
            "success": True,
            "data": result
        }), 200

    except ValueError as error:

        return jsonify({
            "success": False,
            "message": str(error)
        }), 400


@customers_bp.route("/<customer_id>", methods=["GET"])
@business_required(allowed_roles=["owner", "manager"])
def customer_details(customer_id):

    customer_uuid = parse_customer_id(customer_id)

    if not customer_uuid:

        return jsonify({
            "success": False,
            "message": "Invalid customer ID"
        }), 400

    customer = get_customer_by_id(
        customer_uuid,
        g.current_business
    )

    if not customer:

        return jsonify({
            "success": False,
            "message": "Customer not found"
        }), 404

    return jsonify({
        "success": True,
        "data": serialize_customer(customer)
    }), 200


@customers_bp.route("/<customer_id>", methods=["PUT"])
@business_required(allowed_roles=["owner", "manager"])
def edit_customer(customer_id):

    customer_uuid = parse_customer_id(customer_id)

    if not customer_uuid:

        return jsonify({
            "success": False,
            "message": "Invalid customer ID"
        }), 400

    customer = get_customer_by_id(
        customer_uuid,
        g.current_business
    )

    if not customer:

        return jsonify({
            "success": False,
            "message": "Customer not found"
        }), 404

    data = request.get_json(silent=True)

    if not isinstance(data, dict):

        return jsonify({
            "success": False,
            "message": "Valid JSON body required"
        }), 400

    try:

        customer = update_customer(
            customer,
            data
        )

        return jsonify({
            "success": True,
            "message": "Customer updated successfully",
            "data": serialize_customer(customer)
        }), 200

    except ValueError as error:

        return jsonify({
            "success": False,
            "message": str(error)
        }), 400

    except IntegrityError:

        from app.extensions import db
        db.session.rollback()

        return jsonify({
            "success": False,
            "message": "Customer information conflicts with existing records"
        }), 409

    except Exception:

        from app.extensions import db
        db.session.rollback()

        customers_bp.logger.exception(
            "Customer update failed"
        )

        return jsonify({
            "success": False,
            "message": "Unable to update customer"
        }), 500


@customers_bp.route("/<customer_id>", methods=["DELETE"])
@business_required(allowed_roles=["owner", "manager"])
def remove_customer(customer_id):

    customer_uuid = parse_customer_id(customer_id)

    if not customer_uuid:

        return jsonify({
            "success": False,
            "message": "Invalid customer ID"
        }), 400

    customer = get_customer_by_id(
        customer_uuid,
        g.current_business
    )

    if not customer:

        return jsonify({
            "success": False,
            "message": "Customer not found"
        }), 404

    if not customer.is_active:

        return jsonify({
            "success": False,
            "message": "Customer is already inactive"
        }), 400

    try:

        deactivate_customer(customer)

        return jsonify({
            "success": True,
            "message": "Customer deactivated successfully"
        }), 200

    except Exception:

        from app.extensions import db
        db.session.rollback()

        customers_bp.logger.exception(
            "Customer deactivation failed"
        )

        return jsonify({
            "success": False,
            "message": "Unable to deactivate customer"
        }), 500
