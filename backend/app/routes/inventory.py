
import uuid

from flask import Blueprint, request, jsonify, g
from sqlalchemy.exc import IntegrityError

from app.middleware.auth_required import business_required
from app.extensions import db

from app.services.inventory_service import (
    list_categories,
    create_category,
    list_suppliers,
    create_supplier,
    list_items,
    list_technician_requestable_items,
    create_item,
    stock_in,
    adjust_stock,
    list_transactions,
    get_inventory_dashboard,
    get_low_stock_items,
)
from app.services.inventory_service import (
    get_inventory_dashboard,
    get_low_stock_items,
)
from app.services.inventory_dashboard_service import (
    get_low_stock_alerts,
)
inventory_bp = Blueprint("inventory", __name__)


# ---------------------------------------------------------
# COMMON HELPERS
# ---------------------------------------------------------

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

    inventory_bp.logger.exception(
        "Inventory operation failed: %s",
        operation
    )

    return error_response(
        "Unable to complete inventory operation",
        500
    )


# ---------------------------------------------------------
# INVENTORY CATEGORIES
# ---------------------------------------------------------

@inventory_bp.route("/categories", methods=["GET"])
@business_required(allowed_roles=["owner", "manager"])
def get_inventory_categories():

    try:
        categories = list_categories(
            g.current_business
        )

        return jsonify({
            "success": True,
            "data": categories
        }), 200

    except Exception:
        return handle_database_error(
            "Category listing"
        )


@inventory_bp.route("/categories", methods=["POST"])
@business_required(allowed_roles=["owner", "manager"])
def add_inventory_category():

    data = json_body()

    if data is None:
        return error_response(
            "Valid JSON body required",
            400
        )

    try:
        category = create_category(
            g.current_business,
            data
        )

        return jsonify({
            "success": True,
            "message": "Inventory category created successfully",
            "data": category
        }), 201

    except ValueError as error:
        return error_response(str(error), 400)

    except IntegrityError:
        db.session.rollback()

        return error_response(
            "An inventory category with this name already exists",
            409
        )

    except Exception:
        return handle_database_error(
            "Category creation"
        )


# ---------------------------------------------------------
# SUPPLIERS
# ---------------------------------------------------------

@inventory_bp.route("/suppliers", methods=["GET"])
@business_required(allowed_roles=["owner", "manager"])
def get_inventory_suppliers():

    try:
        suppliers = list_suppliers(
            g.current_business
        )

        return jsonify({
            "success": True,
            "data": suppliers
        }), 200

    except Exception:
        return handle_database_error(
            "Supplier listing"
        )


@inventory_bp.route("/suppliers", methods=["POST"])
@business_required(allowed_roles=["owner", "manager"])
def add_inventory_supplier():

    data = json_body()

    if data is None:
        return error_response(
            "Valid JSON body required",
            400
        )

    try:
        supplier = create_supplier(
            g.current_business,
            data
        )

        return jsonify({
            "success": True,
            "message": "Supplier created successfully",
            "data": supplier
        }), 201

    except ValueError as error:
        return error_response(str(error), 400)

    except IntegrityError:
        db.session.rollback()

        return error_response(
            "Supplier information conflicts with existing records",
            409
        )

    except Exception:
        return handle_database_error(
            "Supplier creation"
        )


# ---------------------------------------------------------
# INVENTORY ITEMS
# ---------------------------------------------------------

@inventory_bp.route("/items", methods=["GET"])
@business_required(allowed_roles=["owner", "manager"])
def get_inventory_items():

    search = request.args.get(
        "search",
        ""
    ).strip()

    low_stock_value = request.args.get(
        "low_stock",
        "false"
    ).lower()

    if low_stock_value not in ("true", "false"):
        return error_response(
            "low_stock must be true or false",
            400
        )

    try:
        items = list_items(
            business=g.current_business,
            search=search,
            low_stock=(low_stock_value == "true")
        )

        return jsonify({
            "success": True,
            "data": items
        }), 200

    except ValueError as error:
        return error_response(str(error), 400)

    except Exception:
        return handle_database_error(
            "Inventory item listing"
        )


@inventory_bp.route("/items", methods=["POST"])
@business_required(allowed_roles=["owner", "manager"])
def add_inventory_item():

    data = json_body()

    if data is None:
        return error_response(
            "Valid JSON body required",
            400
        )

    try:
        item = create_item(
            business=g.current_business,
            user=g.current_user,
            data=data
        )

        return jsonify({
            "success": True,
            "message": "Inventory item created successfully",
            "data": item
        }), 201

    except ValueError as error:
        return error_response(str(error), 400)

    except IntegrityError:
        db.session.rollback()

        return error_response(
            "An inventory item with this SKU already exists",
            409
        )

    except Exception:
        return handle_database_error(
            "Inventory item creation"
        )


# ---------------------------------------------------------
# STOCK IN
# ---------------------------------------------------------

@inventory_bp.route(
    "/items/<item_id>/stock-in",
    methods=["POST"]
)
@business_required(allowed_roles=["owner", "manager"])
def add_stock(item_id):

    item_uuid = parse_uuid(item_id)

    if not item_uuid:
        return error_response(
            "Invalid inventory item ID",
            400
        )

    data = json_body()

    if data is None:
        return error_response(
            "Valid JSON body required",
            400
        )

    try:
        result = stock_in(
            business=g.current_business,
            item_id=item_uuid,
            user=g.current_user,
            data=data
        )

        return jsonify({
            "success": True,
            "message": "Stock added successfully",
            "data": result
        }), 200

    except ValueError as error:
        return error_response(str(error), 400)

    except LookupError as error:
        return error_response(str(error), 404)

    except IntegrityError:
        db.session.rollback()

        return error_response(
            "Unable to record stock transaction",
            409
        )

    except Exception:
        return handle_database_error(
            "Stock-in operation"
        )


# ---------------------------------------------------------
# STOCK ADJUSTMENT
# ---------------------------------------------------------

@inventory_bp.route(
    "/items/<item_id>/adjust",
    methods=["POST"]
)
@business_required(allowed_roles=["owner", "manager"])
def adjust_inventory_stock(item_id):

    item_uuid = parse_uuid(item_id)

    if not item_uuid:
        return error_response(
            "Invalid inventory item ID",
            400
        )

    data = json_body()

    if data is None:
        return error_response(
            "Valid JSON body required",
            400
        )

    try:
        result = adjust_stock(
            business=g.current_business,
            item_id=item_uuid,
            user=g.current_user,
            data=data
        )

        return jsonify({
            "success": True,
            "message": "Inventory stock adjusted successfully",
            "data": result
        }), 200

    except ValueError as error:
        return error_response(str(error), 400)

    except LookupError as error:
        return error_response(str(error), 404)

    except IntegrityError:
        db.session.rollback()

        return error_response(
            "Unable to record stock adjustment",
            409
        )

    except Exception:
        return handle_database_error(
            "Stock adjustment"
        )



# ---------------------------------------------------------
# INVENTORY TRANSACTION HISTORY
# ---------------------------------------------------------

@inventory_bp.route("/transactions", methods=["GET"])
@business_required(allowed_roles=["owner", "manager"])
def get_inventory_transactions():

    item_id = request.args.get("item_id")
    transaction_type = request.args.get("transaction_type")

    page = request.args.get("page", "1")
    per_page = request.args.get("per_page", "20")

    if item_id:
        item_uuid = parse_uuid(item_id)

        if not item_uuid:
            return error_response(
                "Invalid inventory item ID",
                400
            )
    else:
        item_uuid = None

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
        result = list_transactions(
            business=g.current_business,
            item_id=item_uuid,
            transaction_type=transaction_type,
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
            "Inventory transaction history"
        )

# ---------------------------------------------------------
# INVENTORY DASHBOARD
# ---------------------------------------------------------

@inventory_bp.route("/dashboard", methods=["GET"])
@business_required(allowed_roles=["owner", "manager"])
def inventory_dashboard():

    try:
        result = get_inventory_dashboard(
            g.current_business
        )

        return jsonify({
            "success": True,
            "data": result
        }), 200

    except Exception:
        return handle_database_error(
            "Inventory dashboard"
        )


# ---------------------------------------------------------
# LOW STOCK ALERTS
# ---------------------------------------------------------

@inventory_bp.route("/low-stock", methods=["GET"])
@business_required(allowed_roles=["owner", "manager"])
def inventory_low_stock():

    try:
        result = get_low_stock_items(
            g.current_business
        )

        return jsonify({
            "success": True,
            "data": result
        }), 200

    except Exception:
        return handle_database_error(
            "Low stock inventory listing"
        )


# ---------------------------------------------------------
# DETAILED LOW STOCK ALERTS
# ---------------------------------------------------------

@inventory_bp.route(
    "/alerts/low-stock",
    methods=["GET"]
)
@business_required(allowed_roles=["owner", "manager"])
def inventory_low_stock_alerts():

    try:
        alerts = get_low_stock_alerts(
            g.current_business
        )

        return jsonify({
            "success": True,
            "data": {
                "total_alerts": len(alerts),
                "alerts": alerts,
            }
        }), 200

    except Exception:
        return handle_database_error(
            "Detailed low-stock alerts"
        )


# ---------------------------------------------------------
# TECHNICIAN: REQUESTABLE INVENTORY ITEMS
# ---------------------------------------------------------

@inventory_bp.route(
    "/technician/items",
    methods=["GET"]
)
@business_required(allowed_roles=["technician"])
def get_technician_inventory_items():

    search = request.args.get(
        "search",
        ""
    ).strip()

    try:
        items = list_technician_requestable_items(
            business=g.current_business,
            search=search
        )

        return jsonify({
            "success": True,
            "data": items
        }), 200

    except Exception:
        return handle_database_error(
            "Technician inventory item listing"
        )