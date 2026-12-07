
from decimal import Decimal

from sqlalchemy import func

from app.extensions import db

from app.models import (
    InventoryItem,
    InventoryTransaction,
    StockRequest,
)

from app.services.inventory_service import (
    serialize_item,
    serialize_transaction,
)


def get_inventory_dashboard(business):

    business_id = business.id

    # -----------------------------------------------------
    # INVENTORY COUNTS
    # -----------------------------------------------------

    active_items_query = InventoryItem.query.filter_by(
        business_id=business_id,
        is_active=True,
    )

    total_items = active_items_query.count()

    out_of_stock_items = active_items_query.filter(
        InventoryItem.quantity_on_hand <= 0
    )

    out_of_stock_count = out_of_stock_items.count()

    low_stock_query = active_items_query.filter(
        InventoryItem.quantity_on_hand > 0,
        InventoryItem.quantity_on_hand
        <= InventoryItem.minimum_stock_level,
    )

    low_stock_count = low_stock_query.count()

    # -----------------------------------------------------
    # INVENTORY VALUE
    # Current quantity multiplied by current purchase price.
    # This is an estimated value, not a weighted-average
    # accounting valuation.
    # -----------------------------------------------------

    inventory_value = (
        db.session.query(
            func.coalesce(
                func.sum(
                    InventoryItem.quantity_on_hand
                    * InventoryItem.purchase_price
                ),
                0,
            )
        )
        .filter(
            InventoryItem.business_id == business_id,
            InventoryItem.is_active.is_(True),
        )
        .scalar()
    )

    # -----------------------------------------------------
    # STOCK REQUEST COUNTS
    # -----------------------------------------------------

    pending_requests = StockRequest.query.filter_by(
        business_id=business_id,
        status="pending",
    ).count()

    approved_requests = StockRequest.query.filter_by(
        business_id=business_id,
        status="approved",
    ).count()

    rejected_requests = StockRequest.query.filter_by(
        business_id=business_id,
        status="rejected",
    ).count()

    # -----------------------------------------------------
    # LOW STOCK ITEMS
    # -----------------------------------------------------

    low_stock_rows = (
        low_stock_query
        .order_by(
            InventoryItem.quantity_on_hand.asc(),
            InventoryItem.part_name.asc(),
        )
        .limit(20)
        .all()
    )

    # -----------------------------------------------------
    # OUT OF STOCK ITEMS
    # -----------------------------------------------------

    out_of_stock_rows = (
        out_of_stock_items
        .order_by(InventoryItem.part_name.asc())
        .limit(20)
        .all()
    )

    # -----------------------------------------------------
    # RECENT INVENTORY TRANSACTIONS
    # -----------------------------------------------------

    recent_transactions = (
        db.session.query(
            InventoryTransaction,
            InventoryItem.part_name,
        )
        .join(
            InventoryItem,
            InventoryItem.id
            == InventoryTransaction.inventory_item_id,
        )
        .filter(
            InventoryTransaction.business_id == business_id,
        )
        .order_by(
            InventoryTransaction.created_at.desc()
        )
        .limit(10)
        .all()
    )

    transaction_data = [
        serialize_transaction(transaction, item_name)
        for transaction, item_name in recent_transactions
    ]

    return {
        "summary": {
            "total_items": total_items,
            "low_stock_count": low_stock_count,
            "out_of_stock_count": out_of_stock_count,
            "pending_requests": pending_requests,
            "approved_requests": approved_requests,
            "rejected_requests": rejected_requests,
            "inventory_value": str(
                Decimal(str(inventory_value or 0))
            ),
        },
        "low_stock_items": [
            serialize_item(item)
            for item in low_stock_rows
        ],
        "out_of_stock_items": [
            serialize_item(item)
            for item in out_of_stock_rows
        ],
        "recent_transactions": transaction_data,
    }


def get_low_stock_alerts(business):

    rows = (
        InventoryItem.query
        .filter(
            InventoryItem.business_id == business.id,
            InventoryItem.is_active.is_(True),
            InventoryItem.quantity_on_hand
            <= InventoryItem.minimum_stock_level,
        )
        .order_by(
            InventoryItem.quantity_on_hand.asc(),
            InventoryItem.part_name.asc(),
        )
        .all()
    )

    alerts = []

    for item in rows:

        is_out_of_stock = item.quantity_on_hand <= 0

        alerts.append({
            "inventory_item_id": str(item.id),
            "part_name": item.part_name,
            "sku": item.sku,
            "current_quantity": str(item.quantity_on_hand),
            "minimum_stock_level": str(item.minimum_stock_level),
            "unit": item.unit,
            "alert_type": (
                "out_of_stock"
                if is_out_of_stock
                else "low_stock"
            ),
            "message": (
                f"{item.part_name} is out of stock"
                if is_out_of_stock
                else (
                    f"{item.part_name} is running low. "
                    f"Current stock: {item.quantity_on_hand} "
                    f"{item.unit}"
                )
            ),
        })

    return alerts
