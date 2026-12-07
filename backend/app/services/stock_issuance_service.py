
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from sqlalchemy import select

from app.extensions import db

from app.models import (
    StockRequest,
    StockRequestItem,
    InventoryItem,
    InventoryTransaction,
    ServiceJobCostEntry,
)

from app.services.stock_request_service import (
    load_stock_request,
    serialize_stock_request,
)


CENT = Decimal("0.01")



def parse_quantity(value, field):
    try:
        quantity = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError(f"{field} must be a valid number")

    if not quantity.is_finite():
        raise ValueError(f"{field} must be finite")

    maximum = Decimal("9999999999.99")

    # Check before quantizing to avoid InvalidOperation on huge values.
    if quantity > maximum:
        raise ValueError(f"{field} is too large")

    try:
        quantity = quantity.quantize(
            CENT,
            rounding=ROUND_HALF_UP
        )
    except InvalidOperation:
        raise ValueError(f"{field} is too large or has invalid precision")

    if quantity <= 0:
        raise ValueError(f"{field} must be greater than zero")

    if quantity > maximum:
        raise ValueError(f"{field} is too large")

    return quantity



def issue_stock_request(
    request_id,
    business,
    issuer,
    data
):
    raw_items = data.get("items")
    issue_notes = data.get("notes")

    if not isinstance(raw_items, list) or not raw_items:
        raise ValueError("At least one item must be selected for issuance")

    if len(raw_items) > 50:
        raise ValueError("A maximum of 50 items can be issued at once")

    if issue_notes is not None:
        if not isinstance(issue_notes, str):
            raise ValueError("Invalid issuance notes")

        if len(issue_notes) > 1000:
            raise ValueError("Issuance notes cannot exceed 1000 characters")

    # Lock the request so two managers cannot issue it concurrently.
    stock_request = (
        db.session.execute(
            select(StockRequest)
            .where(
                StockRequest.id == request_id,
                StockRequest.business_id == business.id,
            )
            .with_for_update()
        )
        .scalar_one_or_none()
    )

    if not stock_request:
        raise LookupError("Stock request not found")

    if stock_request.status != "approved":
        raise ValueError(
            "Only approved stock requests can be issued"
        )

    request_items = (
        db.session.execute(
            select(StockRequestItem)
            .where(
                StockRequestItem.stock_request_id == stock_request.id
            )
            .order_by(StockRequestItem.inventory_item_id)
            .with_for_update()
        )
        .scalars()
        .all()
    )

    request_items_by_id = {
        str(item.id): item
        for item in request_items
    }

    if not request_items:
        raise ValueError("Stock request has no items")

    # Validate the complete payload before changing any stock.
    prepared = []
    seen_ids = set()

    for entry in raw_items:
        if not isinstance(entry, dict):
            raise ValueError("Each issuance item must be an object")

        request_item_id = entry.get("stock_request_item_id")

        if not request_item_id:
            raise ValueError("Stock request item ID is required")

        key = str(request_item_id)

        if key in seen_ids:
            raise ValueError("Duplicate issuance items are not allowed")

        seen_ids.add(key)

        request_item = request_items_by_id.get(key)

        if not request_item:
            raise ValueError(
                "An issuance item does not belong to this stock request"
            )

        quantity = parse_quantity(
            entry.get("quantity"),
            "Issuance quantity"
        )

        remaining_approved = (
            request_item.approved_quantity
            - request_item.issued_quantity
        )

        if quantity > remaining_approved:
            raise ValueError(
                "Issuance quantity cannot exceed the remaining approved quantity"
            )

        prepared.append({
            "request_item": request_item,
            "quantity": quantity,
        })

    # Lock inventory rows in a consistent order to reduce deadlock risk.
    inventory_ids = sorted({
        entry["request_item"].inventory_item_id
        for entry in prepared
    }, key=str)

    inventory_rows = (
        db.session.execute(
            select(InventoryItem)
            .where(
                InventoryItem.business_id == business.id,
                InventoryItem.id.in_(inventory_ids),
                InventoryItem.is_active.is_(True),
            )
            .order_by(InventoryItem.id)
            .with_for_update()
        )
        .scalars()
        .all()
    )

    inventory_by_id = {
        str(item.id): item
        for item in inventory_rows
    }

    if len(inventory_by_id) != len(inventory_ids):
        raise ValueError(
            "One or more requested inventory items are unavailable"
        )

    # Validate stock availability for every line before any deduction.
    for entry in prepared:
        request_item = entry["request_item"]
        quantity = entry["quantity"]

        inventory_item = inventory_by_id[
            str(request_item.inventory_item_id)
        ]

        if inventory_item.quantity_on_hand < quantity:
            raise ValueError(
                f"Insufficient stock for {inventory_item.part_name}. "
                f"Available: {inventory_item.quantity_on_hand}, "
                f"requested: {quantity}"
            )

    # All validations passed. Apply every issuance in this transaction.
    issued_results = []

    for entry in prepared:
        request_item = entry["request_item"]
        quantity = entry["quantity"]

        inventory_item = inventory_by_id[
            str(request_item.inventory_item_id)
        ]

        before = inventory_item.quantity_on_hand
        after = before - quantity

        unit_cost = request_item.unit_cost_snapshot
        total_cost = (quantity * unit_cost).quantize(
            CENT,
            rounding=ROUND_HALF_UP
        )

        inventory_item.quantity_on_hand = after
        request_item.issued_quantity += quantity

        transaction = InventoryTransaction(
            business_id=business.id,
            inventory_item_id=inventory_item.id,
            service_job_id=stock_request.service_job_id,
            stock_request_id=stock_request.id,
            transaction_type="stock_out",
            quantity_change=-quantity,
            quantity_before=before,
            quantity_after=after,
            unit_cost=unit_cost,
            total_cost=total_cost,
            notes=(
                issue_notes.strip()
                if issue_notes and issue_notes.strip()
                else f"Issued against stock request {stock_request.id}"
            ),
            performed_by=issuer.id,
        )

        db.session.add(transaction)

        cost_entry = ServiceJobCostEntry(
            business_id=business.id,
            service_job_id=stock_request.service_job_id,
            category="parts",
            description=(
                f"Inventory issued: {inventory_item.part_name}"
                + (
                    f" (SKU: {inventory_item.sku})"
                    if inventory_item.sku else ""
                )
            ),
            quantity=quantity,
            unit_cost=unit_cost,
            total_cost=total_cost,
            notes=(
                f"Stock request: {stock_request.id}"
                + (
                    f" | {issue_notes.strip()}"
                    if issue_notes and issue_notes.strip()
                    else ""
                )
            ),
            created_by=issuer.id,
        )

        db.session.add(cost_entry)

        issued_results.append({
            "inventory_item_id": str(inventory_item.id),
            "part_name": inventory_item.part_name,
            "issued_quantity": str(quantity),
            "remaining_stock": str(after),
            "unit_cost": str(unit_cost),
            "total_cost": str(total_cost),
        })

    db.session.flush()

    # Commit stock changes, transactions, issued quantities and job costs together.
    db.session.commit()

    updated_request = load_stock_request(
        stock_request.id,
        business
    )

    total_issued_cost = sum(
        (
            Decimal(result["total_cost"])
            for result in issued_results
        ),
        Decimal("0.00")
    )

    return {
        "stock_request": serialize_stock_request(updated_request),
        "issued_items": issued_results,
        "total_issued_cost": str(total_issued_cost),
    }
