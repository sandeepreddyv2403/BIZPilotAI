
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from sqlalchemy import or_

from app.extensions import db
from app.models import (
    InventoryCategory,
    Supplier,
    InventoryItem,
    InventoryTransaction,
    StockRequest,
)
from sqlalchemy import func
from app.services.automation.event_publisher import publish_automation_event
CENT = Decimal("0.01")


def amount(value, field, allow_zero=True):
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError(f"{field} must be a valid number")

    if not result.is_finite():
        raise ValueError(f"{field} must be finite")

    if result < 0 or (not allow_zero and result == 0):
        raise ValueError(f"Invalid {field}")

    result = result.quantize(CENT, rounding=ROUND_HALF_UP)

    if result > Decimal("9999999999.99"):
        raise ValueError(f"{field} is too large")

    return result



def _publish_low_stock_if_crossed(business, item, before, after, user):
    """Publish only when stock crosses from above minimum to at/below minimum."""
    minimum = item.minimum_stock_level or Decimal("0.00")
    if before is not None and before > minimum and after <= minimum:
        publish_automation_event(
            business_id=business.id, event_type="inventory.low_stock",
            aggregate_type="inventory_item", aggregate_id=item.id,
            payload={"item": {
                "id": str(item.id), "sku": item.sku, "part_name": item.part_name,
                "quantity_on_hand": str(after), "minimum_stock_level": str(minimum),
                "unit": item.unit, "performed_by": str(user.id),
            }},
        )


def serialize_category(row):
    return {
        "id": str(row.id),
        "name": row.name,
        "description": row.description,
        "is_active": row.is_active,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


def serialize_supplier(row):
    return {
        "id": str(row.id),
        "supplier_name": row.supplier_name,
        "contact_person": row.contact_person,
        "phone": row.phone,
        "email": row.email,
        "address": row.address,
        "tax_id": row.tax_id,
        "notes": row.notes,
        "is_active": row.is_active,
    }


def serialize_item(row):
    return {
        "id": str(row.id),
        "sku": row.sku,
        "part_name": row.part_name,
        "description": row.description,
        "brand": row.brand,
        "model_compatibility": row.model_compatibility,
        "unit": row.unit,
        "purchase_price": str(row.purchase_price),
        "selling_price": str(row.selling_price),
        "quantity_on_hand": str(row.quantity_on_hand),
        "minimum_stock_level": str(row.minimum_stock_level),
        "is_low_stock": (
            row.quantity_on_hand <= row.minimum_stock_level
        ),
        "category_id": str(row.category_id) if row.category_id else None,
        "category_name": row.category.name if row.category else None,
        "supplier_id": str(row.supplier_id) if row.supplier_id else None,
        "supplier_name": row.supplier.supplier_name if row.supplier else None,
        "is_active": row.is_active,
    }


def list_categories(business):
    rows = InventoryCategory.query.filter_by(
        business_id=business.id
    ).order_by(InventoryCategory.name.asc()).all()

    return [serialize_category(row) for row in rows]


def create_category(business, data):
    name = data.get("name")

    if not isinstance(name, str) or not name.strip():
        raise ValueError("Category name is required")

    name = name.strip()

    if len(name) > 100:
        raise ValueError("Category name cannot exceed 100 characters")

    exists = InventoryCategory.query.filter_by(
        business_id=business.id,
        name=name,
    ).first()

    if exists:
        raise ValueError("This category already exists")

    description = data.get("description")

    if description is not None and not isinstance(description, str):
        raise ValueError("Invalid category description")

    row = InventoryCategory(
        business_id=business.id,
        name=name,
        description=description.strip() if description else None,
    )

    db.session.add(row)
    db.session.commit()

    return serialize_category(row)


def list_suppliers(business):
    rows = Supplier.query.filter_by(
        business_id=business.id
    ).order_by(Supplier.supplier_name.asc()).all()

    return [serialize_supplier(row) for row in rows]


def create_supplier(business, data):
    name = data.get("supplier_name")

    if not isinstance(name, str) or not name.strip():
        raise ValueError("Supplier name is required")

    fields = {
        "contact_person": 150,
        "phone": 30,
        "email": 180,
        "tax_id": 50,
    }

    values = {}

    for field, max_length in fields.items():
        value = data.get(field)

        if value is not None and not isinstance(value, str):
            raise ValueError(f"Invalid {field}")

        if value and len(value.strip()) > max_length:
            raise ValueError(f"{field} is too long")

        values[field] = value.strip() if value and value.strip() else None

    address = data.get("address")
    notes = data.get("notes")

    if address is not None and not isinstance(address, str):
        raise ValueError("Invalid address")

    if notes is not None and not isinstance(notes, str):
        raise ValueError("Invalid notes")

    row = Supplier(
        business_id=business.id,
        supplier_name=name.strip(),
        address=address.strip() if address else None,
        notes=notes.strip() if notes else None,
        **values,
    )

    db.session.add(row)
    db.session.commit()

    return serialize_supplier(row)


def list_items(business, search=None, low_stock=False):
    query = InventoryItem.query.filter_by(
        business_id=business.id
    )

    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                InventoryItem.part_name.ilike(term),
                InventoryItem.sku.ilike(term),
                InventoryItem.brand.ilike(term),
            )
        )

    if low_stock:
        query = query.filter(
            InventoryItem.quantity_on_hand
            <= InventoryItem.minimum_stock_level
        )

    rows = query.order_by(InventoryItem.part_name.asc()).all()

    return [serialize_item(row) for row in rows]


def list_technician_requestable_items(business, search=None):
    query = InventoryItem.query.filter_by(
        business_id=business.id,
        is_active=True
    )

    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                InventoryItem.part_name.ilike(term),
                InventoryItem.sku.ilike(term),
                InventoryItem.brand.ilike(term),
            )
        )

    rows = query.order_by(
        InventoryItem.part_name.asc()
    ).all()

    return [
        {
            "id": str(row.id),
            "sku": row.sku,
            "part_name": row.part_name,
            "brand": row.brand,
            "model_compatibility": row.model_compatibility,
            "unit": row.unit,
            "quantity_on_hand": str(row.quantity_on_hand),
        }
        for row in rows
    ]

def create_item(business, user, data):
    name = data.get("part_name")

    if not isinstance(name, str) or not name.strip():
        raise ValueError("Part name is required")

    sku = data.get("sku")

    if sku is not None and not isinstance(sku, str):
        raise ValueError("Invalid SKU")

    sku = sku.strip() if sku and sku.strip() else None

    if sku and InventoryItem.query.filter_by(
        business_id=business.id,
        sku=sku,
    ).first():
        raise ValueError("This SKU already exists")

    category_id = data.get("category_id")
    supplier_id = data.get("supplier_id")

    category = None
    supplier = None

    if category_id:
        category = InventoryCategory.query.filter_by(
            id=category_id,
            business_id=business.id,
            is_active=True,
        ).first()

        if not category:
            raise ValueError("Invalid inventory category")

    if supplier_id:
        supplier = Supplier.query.filter_by(
            id=supplier_id,
            business_id=business.id,
            is_active=True,
        ).first()

        if not supplier:
            raise ValueError("Invalid supplier")

    purchase_price = amount(
        data.get("purchase_price", 0),
        "Purchase price",
    )

    selling_price = amount(
        data.get("selling_price", 0),
        "Selling price",
    )

    minimum_stock = amount(
        data.get("minimum_stock_level", 0),
        "Minimum stock level",
    )

    initial_quantity = amount(
        data.get("initial_quantity", 0),
        "Initial quantity",
    )

    unit = data.get("unit", "piece")

    if not isinstance(unit, str) or not unit.strip() or len(unit) > 30:
        raise ValueError("Invalid unit")

    row = InventoryItem(
        business_id=business.id,
        category_id=category.id if category else None,
        supplier_id=supplier.id if supplier else None,
        sku=sku,
        part_name=name.strip(),
        description=data.get("description"),
        brand=data.get("brand"),
        model_compatibility=data.get("model_compatibility"),
        unit=unit.strip(),
        purchase_price=purchase_price,
        selling_price=selling_price,
        quantity_on_hand=initial_quantity,
        minimum_stock_level=minimum_stock,
    )

    db.session.add(row)
    db.session.flush()

    if minimum_stock > 0 and initial_quantity <= minimum_stock:
        _publish_low_stock_if_crossed(business, row, minimum_stock + Decimal("0.01"), initial_quantity, user)

    if initial_quantity > 0:
        db.session.add(
            InventoryTransaction(
                business_id=business.id,
                inventory_item_id=row.id,
                transaction_type="stock_in",
                quantity_change=initial_quantity,
                quantity_before=Decimal("0.00"),
                quantity_after=initial_quantity,
                unit_cost=purchase_price,
                total_cost=(initial_quantity * purchase_price).quantize(CENT),
                notes="Opening inventory",
                performed_by=user.id,
            )
        )

    db.session.commit()

    return serialize_item(row)


def stock_in(business, item_id, user, data):
    quantity = amount(
        data.get("quantity"),
        "Quantity",
        allow_zero=False,
    )

    unit_cost = amount(
        data.get("unit_cost"),
        "Unit cost",
    )

    item = InventoryItem.query.filter_by(
        id=item_id,
        business_id=business.id,
    ).with_for_update().first()

    if not item:
        raise LookupError("Inventory item not found")

    before = item.quantity_on_hand
    after = before + quantity

    item.quantity_on_hand = after
    item.purchase_price = unit_cost

    transaction = InventoryTransaction(
        business_id=business.id,
        inventory_item_id=item.id,
        transaction_type="stock_in",
        quantity_change=quantity,
        quantity_before=before,
        quantity_after=after,
        unit_cost=unit_cost,
        total_cost=(quantity * unit_cost).quantize(CENT),
        reference_number=data.get("reference_number"),
        notes=data.get("notes"),
        performed_by=user.id,
    )

    db.session.add(transaction)
    db.session.commit()

    return {
        "item": serialize_item(item),
        "transaction_id": str(transaction.id),
    }


def adjust_stock(business, item_id, user, data):
    change = amount(
        data.get("quantity_change"),
        "Quantity change",
    )

    if data.get("direction") == "out":
        change = -change
    elif data.get("direction") != "in":
        raise ValueError("Direction must be in or out")

    if change == 0:
        raise ValueError("Adjustment quantity cannot be zero")

    item = InventoryItem.query.filter_by(
        id=item_id,
        business_id=business.id,
    ).with_for_update().first()

    if not item:
        raise LookupError("Inventory item not found")

    before = item.quantity_on_hand
    after = before + change

    if after < 0:
        raise ValueError("Insufficient stock for this adjustment")

    transaction = InventoryTransaction(
        business_id=business.id,
        inventory_item_id=item.id,
        transaction_type="adjustment",
        quantity_change=change,
        quantity_before=before,
        quantity_after=after,
        unit_cost=item.purchase_price,
        total_cost=(abs(change) * item.purchase_price).quantize(CENT),
        notes=data.get("notes"),
        performed_by=user.id,
    )

    item.quantity_on_hand = after
    db.session.add(transaction)
    _publish_low_stock_if_crossed(business, item, before, after, user)
    db.session.commit()

    return {
        "item": serialize_item(item),
        "transaction_id": str(transaction.id),
    }



# ---------------------------------------------------------
# INVENTORY TRANSACTION HISTORY
# ---------------------------------------------------------

def serialize_transaction(row, item_name=None):
    return {
        "id": str(row.id),
        "inventory_item_id": str(row.inventory_item_id),
        "item_name": item_name,
        "service_job_id": (
            str(row.service_job_id)
            if row.service_job_id else None
        ),
        "stock_request_id": (
            str(row.stock_request_id)
            if row.stock_request_id else None
        ),
        "transaction_type": row.transaction_type,
        "quantity_change": str(row.quantity_change),
        "quantity_before": str(row.quantity_before),
        "quantity_after": str(row.quantity_after),
        "unit_cost": str(row.unit_cost),
        "total_cost": str(row.total_cost),
        "reference_number": row.reference_number,
        "notes": row.notes,
        "performed_by": str(row.performed_by),
        "created_at": (
            row.created_at.isoformat()
            if row.created_at else None
        ),
    }


def list_transactions(
    business,
    item_id=None,
    transaction_type=None,
    page=1,
    per_page=20
):
    query = (
        db.session.query(
            InventoryTransaction,
            InventoryItem.part_name
        )
        .join(
            InventoryItem,
            InventoryTransaction.inventory_item_id
            == InventoryItem.id
        )
        .filter(
            InventoryTransaction.business_id == business.id
        )
    )

    if item_id:
        query = query.filter(
            InventoryTransaction.inventory_item_id == item_id
        )

    if transaction_type:
        allowed_types = {
            "stock_in",
            "stock_out",
            "adjustment",
        }

        if transaction_type not in allowed_types:
            raise ValueError("Invalid transaction type")

        query = query.filter(
            InventoryTransaction.transaction_type == transaction_type
        )

    total = query.count()

    rows = (
        query
        .order_by(InventoryTransaction.created_at.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )

    return {
        "items": [
            serialize_transaction(transaction, item_name)
            for transaction, item_name in rows
        ],
        "pagination": {
            "page": page,
            "per_page": per_page,
            "total": total,
            "total_pages": (
                (total + per_page - 1) // per_page
            ),
        }
    }



# ---------------------------------------------------------
# INVENTORY DASHBOARD
# ---------------------------------------------------------

def get_inventory_dashboard(business):

    base_query = InventoryItem.query.filter_by(
        business_id=business.id,
        is_active=True
    )

    total_items = base_query.count()

    total_quantity = (
        db.session.query(
            func.coalesce(
                func.sum(InventoryItem.quantity_on_hand),
                0
            )
        )
        .filter(
            InventoryItem.business_id == business.id,
            InventoryItem.is_active.is_(True)
        )
        .scalar()
    )

    total_stock_value = (
        db.session.query(
            func.coalesce(
                func.sum(
                    InventoryItem.quantity_on_hand
                    * InventoryItem.purchase_price
                ),
                0
            )
        )
        .filter(
            InventoryItem.business_id == business.id,
            InventoryItem.is_active.is_(True)
        )
        .scalar()
    )

    low_stock_count = base_query.filter(
        InventoryItem.quantity_on_hand
        <= InventoryItem.minimum_stock_level,
        InventoryItem.quantity_on_hand > 0
    ).count()

    out_of_stock_count = base_query.filter(
        InventoryItem.quantity_on_hand <= 0
    ).count()

    pending_requests = StockRequest.query.filter_by(
        business_id=business.id,
        status="pending"
    ).count()

    recent_rows = (
        db.session.query(
            InventoryTransaction,
            InventoryItem.part_name,
            InventoryItem.sku
        )
        .join(
            InventoryItem,
            InventoryTransaction.inventory_item_id
            == InventoryItem.id
        )
        .filter(
            InventoryTransaction.business_id == business.id
        )
        .order_by(
            InventoryTransaction.created_at.desc()
        )
        .limit(10)
        .all()
    )

    recent_transactions = []

    for transaction, part_name, sku in recent_rows:
        recent_transactions.append({
            "id": str(transaction.id),
            "inventory_item_id": str(
                transaction.inventory_item_id
            ),
            "part_name": part_name,
            "sku": sku,
            "transaction_type": transaction.transaction_type,
            "quantity_change": str(
                transaction.quantity_change
            ),
            "quantity_before": str(
                transaction.quantity_before
            ),
            "quantity_after": str(
                transaction.quantity_after
            ),
            "total_cost": str(transaction.total_cost),
            "created_at": (
                transaction.created_at.isoformat()
                if transaction.created_at else None
            )
        })

    return {
        "summary": {
            "total_items": total_items,
            "total_quantity": str(total_quantity),
            "total_stock_value": str(total_stock_value),
            "low_stock_count": low_stock_count,
            "out_of_stock_count": out_of_stock_count,
            "pending_requests": pending_requests
        },
        "recent_transactions": recent_transactions
    }


# ---------------------------------------------------------
# LOW STOCK INVENTORY
# ---------------------------------------------------------

def get_low_stock_items(business):

    rows = (
        InventoryItem.query
        .filter(
            InventoryItem.business_id == business.id,
            InventoryItem.is_active.is_(True),
            InventoryItem.quantity_on_hand
            <= InventoryItem.minimum_stock_level
        )
        .order_by(
            InventoryItem.quantity_on_hand.asc(),
            InventoryItem.part_name.asc()
        )
        .all()
    )

    result = []

    for item in rows:
        status = (
            "out_of_stock"
            if item.quantity_on_hand <= 0
            else "low_stock"
        )

        result.append({
            **serialize_item(item),
            "stock_status": status,
            "shortage_quantity": str(
                max(
                    Decimal("0.00"),
                    item.minimum_stock_level
                    - item.quantity_on_hand
                )
            )
        })

    return {
        "total": len(result),
        "items": result
    }
