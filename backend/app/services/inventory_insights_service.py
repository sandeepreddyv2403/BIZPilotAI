
from datetime import datetime, timedelta, timezone

from sqlalchemy import func

from app.extensions import db
from app.models.inventory_item import InventoryItem
from app.models.inventory_transaction import InventoryTransaction


def _number(value):
    """Convert Decimal and numeric database values to JSON-safe numbers."""
    return float(value or 0)


def _serialize_stock_item(item):
    quantity = _number(item.quantity_on_hand)
    minimum = _number(item.minimum_stock_level)

    return {
        "part_name": item.part_name,
        "sku": item.sku,
        "brand": item.brand,
        "unit": item.unit,
        "quantity_on_hand": quantity,
        "minimum_stock_level": minimum,
        "suggested_restock_quantity": max(minimum - quantity, 0),
        "purchase_price": _number(item.purchase_price),
    }


def get_business_inventory_insights(business_id):
    """
    Build inventory intelligence for one business.

    Reads inventory items and stock transactions only.
    Does not modify inventory or issue stock.
    """

    now = datetime.now(timezone.utc)
    recent_cutoff = now - timedelta(days=30)

    # Only active inventory items are included in stock metrics.
    base_query = InventoryItem.query.filter(
        InventoryItem.business_id == business_id,
        InventoryItem.is_active.is_(True),
    )

    totals = (
        db.session.query(
            func.count(InventoryItem.id),
            func.coalesce(
                func.sum(InventoryItem.quantity_on_hand), 0
            ),
            func.coalesce(
                func.sum(
                    InventoryItem.purchase_price
                    * InventoryItem.quantity_on_hand
                ),
                0,
            ),
        )
        .filter(
            InventoryItem.business_id == business_id,
            InventoryItem.is_active.is_(True),
        )
        .one()
    )

    total_items = int(totals[0] or 0)
    total_units = _number(totals[1])
    inventory_value = _number(totals[2])

    # Out-of-stock items are reported separately.
    out_of_stock_items = (
        base_query
        .filter(InventoryItem.quantity_on_hand <= 0)
        .order_by(InventoryItem.part_name.asc())
        .limit(20)
        .all()
    )

    out_of_stock_count = (
        base_query
        .filter(InventoryItem.quantity_on_hand <= 0)
        .count()
    )

    # Low stock means positive stock at or below its configured minimum.
    low_stock_items = (
        base_query
        .filter(
            InventoryItem.quantity_on_hand > 0,
            InventoryItem.minimum_stock_level > 0,
            InventoryItem.quantity_on_hand
            <= InventoryItem.minimum_stock_level,
        )
        .order_by(
            InventoryItem.quantity_on_hand.asc(),
            InventoryItem.part_name.asc(),
        )
        .limit(20)
        .all()
    )

    low_stock_count = (
        base_query
        .filter(
            InventoryItem.quantity_on_hand > 0,
            InventoryItem.minimum_stock_level > 0,
            InventoryItem.quantity_on_hand
            <= InventoryItem.minimum_stock_level,
        )
        .count()
    )

    # Recent stock usage: stock_out transactions with negative quantities.
    usage_rows = (
        db.session.query(
            InventoryItem.part_name,
            InventoryItem.sku,
            InventoryItem.unit,
            func.sum(
                -InventoryTransaction.quantity_change
            ).label("quantity_used"),
            func.count(
                InventoryTransaction.id
            ).label("transaction_count"),
        )
        .join(
            InventoryItem,
            InventoryItem.id == InventoryTransaction.inventory_item_id,
        )
        .filter(
            InventoryTransaction.business_id == business_id,
            InventoryItem.business_id == business_id,
            InventoryItem.is_active.is_(True),
            InventoryTransaction.transaction_type == "stock_out",
            InventoryTransaction.quantity_change < 0,
            InventoryTransaction.created_at >= recent_cutoff,
        )
        .group_by(
            InventoryItem.id,
            InventoryItem.part_name,
            InventoryItem.sku,
            InventoryItem.unit,
        )
        .order_by(
            func.sum(-InventoryTransaction.quantity_change).desc()
        )
        .limit(10)
        .all()
    )

    total_stock_issued = (
        db.session.query(
            func.coalesce(
                func.sum(-InventoryTransaction.quantity_change), 0
            )
        )
        .filter(
            InventoryTransaction.business_id == business_id,
            InventoryTransaction.transaction_type == "stock_out",
            InventoryTransaction.quantity_change < 0,
            InventoryTransaction.created_at >= recent_cutoff,
        )
        .scalar()
    )

    most_used_items = [
        {
            "part_name": row.part_name,
            "sku": row.sku,
            "unit": row.unit,
            "quantity_used": _number(row.quantity_used),
            "transaction_count": int(row.transaction_count or 0),
        }
        for row in usage_rows
    ]

    return {
        "total_items": total_items,
        "total_units_in_stock": total_units,
        "inventory_value_at_purchase_price": round(
            inventory_value, 2
        ),
        "low_stock_items_count": low_stock_count,
        "out_of_stock_items_count": out_of_stock_count,
        "low_stock_items": [
            _serialize_stock_item(item)
            for item in low_stock_items
        ],
        "out_of_stock_items": [
            _serialize_stock_item(item)
            for item in out_of_stock_items
        ],
        "stock_issued_last_30_days": _number(
            total_stock_issued
        ),
        "most_used_items_last_30_days": most_used_items,
        "reporting_period_days": 30,
        "generated_at": now.isoformat(),
    }
