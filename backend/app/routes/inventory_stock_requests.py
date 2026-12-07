
import uuid

from flask import Blueprint, request, jsonify, g
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.middleware.auth_required import business_required

from app.services.stock_request_service import (
    create_stock_request,
    list_technician_stock_requests,
    list_business_stock_requests,
    get_technician_stock_request,
    review_stock_request,
    load_stock_request,
    serialize_stock_request,
)
from app.services.stock_issuance_service import (
    issue_stock_request,
)

inventory_stock_requests_bp = Blueprint(
    "inventory_stock_requests",
    __name__
)


def parse_uuid(value):
    try:
        return uuid.UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        return None


def json_body():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return None

    return data


def error_response(message, status):
    return jsonify({
        "success": False,
        "message": message
    }), status


def handle_database_error(operation):
    db.session.rollback()

    inventory_stock_requests_bp.logger.exception(
        "Stock request operation failed: %s",
        operation
    )

    return error_response(
        "Unable to complete stock request operation",
        500
    )


# ---------------------------------------------------------
# TECHNICIAN: CREATE STOCK REQUEST
# ---------------------------------------------------------

@inventory_stock_requests_bp.route(
    "/requests",
    methods=["POST"]
)
@business_required(allowed_roles=["technician"])
def create_request():

    data = json_body()

    if data is None:
        return error_response(
            "Valid JSON body required",
            400
        )

    try:
        stock_request = create_stock_request(
            business=g.current_business,
            technician=g.current_user,
            data=data
        )

        return jsonify({
            "success": True,
            "message": "Stock request submitted successfully",
            "data": serialize_stock_request(stock_request)
        }), 201

    except ValueError as error:
        return error_response(str(error), 400)

    except IntegrityError:
        db.session.rollback()

        return error_response(
            "Stock request conflicts with existing records",
            409
        )

    except Exception:
        return handle_database_error(
            "Stock request creation"
        )


# ---------------------------------------------------------
# TECHNICIAN: MY REQUESTS
# ---------------------------------------------------------

@inventory_stock_requests_bp.route(
    "/requests/mine",
    methods=["GET"]
)
@business_required(allowed_roles=["technician"])
def get_my_requests():

    try:
        requests_list = list_technician_stock_requests(
            business=g.current_business,
            technician=g.current_user
        )

        return jsonify({
            "success": True,
            "data": requests_list
        }), 200

    except Exception:
        return handle_database_error(
            "Technician stock request listing"
        )


# ---------------------------------------------------------
# TECHNICIAN: REQUEST DETAILS
# ---------------------------------------------------------

@inventory_stock_requests_bp.route(
    "/requests/mine/<request_id>",
    methods=["GET"]
)
@business_required(allowed_roles=["technician"])
def get_my_request_details(request_id):

    request_uuid = parse_uuid(request_id)

    if not request_uuid:
        return error_response(
            "Invalid stock request ID",
            400
        )

    try:
        result = get_technician_stock_request(
            request_id=request_uuid,
            business=g.current_business,
            technician=g.current_user
        )

        if not result:
            return error_response(
                "Stock request not found",
                404
            )

        return jsonify({
            "success": True,
            "data": result
        }), 200

    except Exception:
        return handle_database_error(
            "Technician stock request details"
        )


# ---------------------------------------------------------
# OWNER / MANAGER: ALL REQUESTS
# ---------------------------------------------------------

@inventory_stock_requests_bp.route(
    "/requests",
    methods=["GET"]
)
@business_required(allowed_roles=["owner", "manager"])
def get_business_requests():

    status = request.args.get("status")

    page = request.args.get("page", "1")
    per_page = request.args.get("per_page", "20")

    try:
        page = int(page)
        per_page = int(per_page)

    except ValueError:
        return error_response(
            "Page and per_page must be integers",
            400
        )

    if page < 1 or per_page < 1 or per_page > 100:
        return error_response(
            "Invalid pagination values",
            400
        )

    try:
        result = list_business_stock_requests(
            business=g.current_business,
            status=status,
            page=page,
            per_page=per_page
        )

        return jsonify({
            "success": True,
            "data": result
        }), 200

    except ValueError as error:
        return error_response(str(error), 400)

    except Exception:
        return handle_database_error(
            "Business stock request listing"
        )


# ---------------------------------------------------------
# OWNER / MANAGER: REQUEST DETAILS
# ---------------------------------------------------------

@inventory_stock_requests_bp.route(
    "/requests/<request_id>",
    methods=["GET"]
)
@business_required(allowed_roles=["owner", "manager"])
def get_business_request_details(request_id):

    request_uuid = parse_uuid(request_id)

    if not request_uuid:
        return error_response(
            "Invalid stock request ID",
            400
        )

    try:
        stock_request = load_stock_request(
            request_uuid,
            g.current_business
        )

        if not stock_request:
            return error_response(
                "Stock request not found",
                404
            )

        return jsonify({
            "success": True,
            "data": serialize_stock_request(stock_request)
        }), 200

    except Exception:
        return handle_database_error(
            "Business stock request details"
        )


# ---------------------------------------------------------
# OWNER / MANAGER: REVIEW REQUEST
# ---------------------------------------------------------

@inventory_stock_requests_bp.route(
    "/requests/<request_id>/review",
    methods=["PATCH"]
)
@business_required(allowed_roles=["owner", "manager"])
def review_request(request_id):

    request_uuid = parse_uuid(request_id)

    if not request_uuid:
        return error_response(
            "Invalid stock request ID",
            400
        )

    data = json_body()

    if data is None:
        return error_response(
            "Valid JSON body required",
            400
        )

    try:
        stock_request = review_stock_request(
            request_id=request_uuid,
            business=g.current_business,
            reviewer=g.current_user,
            data=data
        )

        return jsonify({
            "success": True,
            "message": (
                "Stock request approved successfully"
                if stock_request.status == "approved"
                else "Stock request rejected successfully"
            ),
            "data": serialize_stock_request(stock_request)
        }), 200

    except ValueError as error:
        return error_response(str(error), 400)

    except LookupError as error:
        return error_response(str(error), 404)

    except IntegrityError:
        db.session.rollback()

        return error_response(
            "Unable to review stock request",
            409
        )

    except Exception:
        return handle_database_error(
            "Stock request review"
        )




# ---------------------------------------------------------
# OWNER / MANAGER: ISSUE APPROVED STOCK
# ---------------------------------------------------------

@inventory_stock_requests_bp.route(
    "/requests/<request_id>/issue",
    methods=["POST"]
)
@business_required(allowed_roles=["owner", "manager"])
def issue_request_stock(request_id):

    request_uuid = parse_uuid(request_id)

    if not request_uuid:
        return error_response(
            "Invalid stock request ID",
            400
        )

    data = json_body()

    if data is None:
        return error_response(
            "Valid JSON body required",
            400
        )

    try:
        result = issue_stock_request(
            request_id=request_uuid,
            business=g.current_business,
            issuer=g.current_user,
            data=data
        )

        return jsonify({
            "success": True,
            "message": "Stock issued successfully and job costing updated",
            "data": result
        }), 200

    except ValueError as error:
        db.session.rollback()
        return error_response(str(error), 400)

    except LookupError as error:
        db.session.rollback()
        return error_response(str(error), 404)

    except IntegrityError:
        db.session.rollback()
        return error_response(
            "Unable to record stock issuance and job costing",
            409
        )

    except Exception:
        return handle_database_error(
            "Stock request issuance"
        )
