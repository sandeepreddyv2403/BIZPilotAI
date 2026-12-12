from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from sqlalchemy import func

from app.extensions import db
from app.models.inventory_item import InventoryItem
from app.models.inventory_transaction import InventoryTransaction


def _number(value):
    return float(value or 0)


def _parse_date(value, fallback):
    if not value:
        return fallback
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValueError("Dates must use YYYY-MM-DD format.")


def get_inventory_analytics(business_id, start_value=None, end_value=None):
    """Read-only inventory analytics scoped to one business."""
    today = datetime.now(timezone.utc).date()
    end_day = _parse_date(end_value, today)
    start_day = _parse_date(start_value, end_day - timedelta(days=29))
    if start_day > end_day:
        raise ValueError("Start date cannot be after end date.")
    if (end_day - start_day).days > 366:
        raise ValueError("Please select a date range of 366 days or less.")

    start_dt = datetime.combine(start_day, time.min, tzinfo=timezone.utc)
    end_dt = datetime.combine(end_day + timedelta(days=1), time.min, tzinfo=timezone.utc)

    active_items = InventoryItem.query.filter(
        InventoryItem.business_id == business_id,
        InventoryItem.is_active.is_(True),
    )

    item_totals = db.session.query(
        func.count(InventoryItem.id),
        func.coalesce(func.sum(InventoryItem.quantity_on_hand), 0),
        func.coalesce(func.sum(InventoryItem.quantity_on_hand * InventoryItem.purchase_price), 0),
    ).filter(
        InventoryItem.business_id == business_id,
        InventoryItem.is_active.is_(True),
    ).one()

    transactions = InventoryTransaction.query.filter(
        InventoryTransaction.business_id == business_id,
        InventoryTransaction.created_at >= start_dt,
        InventoryTransaction.created_at < end_dt,
    )

    issued = transactions.filter(
        InventoryTransaction.transaction_type == "stock_out",
        InventoryTransaction.quantity_change < 0,
    )
    received = transactions.filter(
        InventoryTransaction.transaction_type == "stock_in",
        InventoryTransaction.quantity_change > 0,
    )

    issued_qty = issued.with_entities(
        func.coalesce(func.sum(-InventoryTransaction.quantity_change), 0)
    ).scalar()
    purchase_qty = received.with_entities(
        func.coalesce(func.sum(InventoryTransaction.quantity_change), 0)
    ).scalar()
    purchase_value = received.with_entities(
        func.coalesce(func.sum(InventoryTransaction.total_cost), 0)
    ).scalar()
    issued_value = issued.with_entities(
        func.coalesce(func.sum(InventoryTransaction.total_cost), 0)
    ).scalar()

    movement_rows = db.session.query(
        InventoryItem.id,
        InventoryItem.part_name,
        InventoryItem.sku,
        InventoryItem.unit,
        InventoryItem.quantity_on_hand,
        InventoryItem.purchase_price,
        func.coalesce(func.sum(-InventoryTransaction.quantity_change), 0).label("quantity_used"),
        func.count(InventoryTransaction.id).label("issue_count"),
    ).outerjoin(
        InventoryTransaction,
        (InventoryTransaction.inventory_item_id == InventoryItem.id)
        & (InventoryTransaction.business_id == business_id)
        & (InventoryTransaction.transaction_type == "stock_out")
        & (InventoryTransaction.quantity_change < 0)
        & (InventoryTransaction.created_at >= start_dt)
        & (InventoryTransaction.created_at < end_dt),
    ).filter(
        InventoryItem.business_id == business_id,
        InventoryItem.is_active.is_(True),
    ).group_by(
        InventoryItem.id, InventoryItem.part_name, InventoryItem.sku,
        InventoryItem.unit, InventoryItem.quantity_on_hand,
        InventoryItem.purchase_price,
    ).all()

    movement = [{
        "item_id": str(row.id),
        "part_name": row.part_name,
        "sku": row.sku,
        "unit": row.unit,
        "quantity_on_hand": _number(row.quantity_on_hand),
        "quantity_used": _number(row.quantity_used),
        "issue_count": int(row.issue_count or 0),
        "current_stock_value": round(_number(row.quantity_on_hand) * _number(row.purchase_price), 2),
    } for row in movement_rows]

    # Fast-moving is ranked by recorded issued quantity in the selected period.
    fast_moving = sorted(
        [item for item in movement if item["quantity_used"] > 0],
        key=lambda item: item["quantity_used"], reverse=True,
    )[:10]
    # Slow-moving includes stocked items with no recorded issues first, then the lowest movement.
    slow_moving = sorted(
        [item for item in movement if item["quantity_on_hand"] > 0],
        key=lambda item: (item["quantity_used"] > 0, item["quantity_used"], item["part_name"].lower()),
    )[:10]

    daily_purchase_rows = db.session.query(
        func.date(InventoryTransaction.created_at).label("day"),
        func.coalesce(func.sum(InventoryTransaction.total_cost), 0).label("purchase_value"),
        func.coalesce(func.sum(InventoryTransaction.quantity_change), 0).label("quantity_received"),
    ).filter(
        InventoryTransaction.business_id == business_id,
        InventoryTransaction.transaction_type == "stock_in",
        InventoryTransaction.quantity_change > 0,
        InventoryTransaction.created_at >= start_dt,
        InventoryTransaction.created_at < end_dt,
    ).group_by(func.date(InventoryTransaction.created_at)).order_by(func.date(InventoryTransaction.created_at)).all()

    purchase_trend = [{
        "date": row.day.isoformat() if hasattr(row.day, "isoformat") else str(row.day),
        "purchase_value": _number(row.purchase_value),
        "quantity_received": _number(row.quantity_received),
    } for row in daily_purchase_rows]

    low_stock_count = active_items.filter(
        InventoryItem.quantity_on_hand > 0,
        InventoryItem.minimum_stock_level > 0,
        InventoryItem.quantity_on_hand <= InventoryItem.minimum_stock_level,
    ).count()
    out_of_stock_count = active_items.filter(InventoryItem.quantity_on_hand <= 0).count()

    return {
        "period": {"start_date": start_day.isoformat(), "end_date": end_day.isoformat(), "days": (end_day - start_day).days + 1},
        "summary": {
            "active_items": int(item_totals[0] or 0),
            "total_units_on_hand": _number(item_totals[1]),
            "current_inventory_value": round(_number(item_totals[2]), 2),
            "low_stock_items": low_stock_count,
            "out_of_stock_items": out_of_stock_count,
            "quantity_issued": _number(issued_qty),
            "quantity_purchased": _number(purchase_qty),
            "purchase_value": round(_number(purchase_value), 2),
            "issued_transaction_cost": round(_number(issued_value), 2),
        },
        "fast_moving_items": fast_moving,
        "slow_moving_items": slow_moving,
        "purchase_trend": purchase_trend,
        "notes": [
            "Fast- and slow-moving rankings use recorded stock_out transactions in the selected date range.",
            "Purchase value uses recorded stock_in transaction total_cost; it is not inferred from current stock valuation.",
            "Current inventory value is quantity on hand multiplied by each item's current purchase price, not a weighted-average accounting valuation.",
            "Adjustments are excluded from consumption and purchase trends.",
        ],
    }
