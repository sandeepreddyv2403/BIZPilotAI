
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.extensions import db
from app.models import (
    StockRequest,
    StockRequestItem,
    InventoryItem,
    ServiceJob,
)
import uuid

CENT = Decimal("0.01")



def parse_quantity(value, field, allow_zero=False):
    try:
        quantity = Decimal(str(value))

        if not quantity.is_finite():
            raise ValueError(f"{field} must be finite")

        if quantity < 0 or (not allow_zero and quantity == 0):
            raise ValueError(f"Invalid {field}")

        if quantity > Decimal("9999999999.99"):
            raise ValueError(f"{field} is too large")

        quantity = quantity.quantize(
            CENT,
            rounding=ROUND_HALF_UP
        )

        if quantity < 0 or (not allow_zero and quantity == 0):
            raise ValueError(f"Invalid {field}")

        return quantity

    except (InvalidOperation, ValueError, TypeError) as error:
        if isinstance(error, ValueError):
            raise

        raise ValueError(f"{field} must be a valid number")



def serialize_stock_request(stock_request):
    items = []

    for request_item in stock_request.items:
        inventory_item = request_item.item

        items.append({
            "id": str(request_item.id),
            "inventory_item_id": str(request_item.inventory_item_id),
            "part_name": (
                inventory_item.part_name
                if inventory_item else None
            ),
            "sku": (
                inventory_item.sku
                if inventory_item else None
            ),
            "unit": (
                inventory_item.unit
                if inventory_item else None
            ),
            "requested_quantity": str(
                request_item.requested_quantity
            ),
            "approved_quantity": str(
                request_item.approved_quantity
            ),
            "issued_quantity": str(
                request_item.issued_quantity
            ),
            "unit_cost_snapshot": str(
                request_item.unit_cost_snapshot
            ),
            "notes": request_item.notes,
        })

    job = stock_request.service_job
    technician = stock_request.technician
    reviewer = stock_request.reviewer

    return {
        "id": str(stock_request.id),
        "business_id": str(stock_request.business_id),
        "service_job_id": str(stock_request.service_job_id),
        "job_number": job.job_number if job else None,
        "technician_id": str(stock_request.technician_id),
        "technician_name": (
            technician.full_name if technician else None
        ),
        "status": stock_request.status,
        "request_notes": stock_request.request_notes,
        "review_notes": stock_request.review_notes,
        "reviewed_by": (
            str(stock_request.reviewed_by)
            if stock_request.reviewed_by else None
        ),
        "reviewer_name": (
            reviewer.full_name if reviewer else None
        ),
        "reviewed_at": (
            stock_request.reviewed_at.isoformat()
            if stock_request.reviewed_at else None
        ),
        "created_at": (
            stock_request.created_at.isoformat()
            if stock_request.created_at else None
        ),
        "updated_at": (
            stock_request.updated_at.isoformat()
            if stock_request.updated_at else None
        ),
        "items": items,
    }


def load_stock_request(request_id, business):
    return (
        StockRequest.query
        .options(
            selectinload(StockRequest.items)
            .selectinload(StockRequestItem.item),
            selectinload(StockRequest.service_job),
            selectinload(StockRequest.technician),
            selectinload(StockRequest.reviewer),
        )
        .filter(
            StockRequest.id == request_id,
            StockRequest.business_id == business.id,
        )
        .first()
    )


def create_stock_request(business, technician, data):
    try:
        service_job_id = uuid.UUID(str(data.get("service_job_id")))
    except (ValueError, TypeError, AttributeError):
        raise ValueError("Invalid service job ID")
    raw_items = data.get("items")
    request_notes = data.get("request_notes")

    if not service_job_id:
        raise ValueError("Service job ID is required")

    if not isinstance(raw_items, list) or not raw_items:
        raise ValueError("At least one inventory item is required")

    if len(raw_items) > 50:
        raise ValueError("A request cannot contain more than 50 items")

    if request_notes is not None:
        if not isinstance(request_notes, str):
            raise ValueError("Invalid request notes")

        if len(request_notes) > 2000:
            raise ValueError("Request notes cannot exceed 2000 characters")

    # A technician can request parts only for their assigned job.
    service_job = ServiceJob.query.filter_by(
        id=service_job_id,
        business_id=business.id,
        assigned_technician_id=technician.id,
    ).first()

    if not service_job:
        raise ValueError(
            "Service job not found or not assigned to you"
        )

    prepared_items = []
    seen_item_ids = set()

    for entry in raw_items:
        if not isinstance(entry, dict):
            raise ValueError("Each requested item must be an object")

        try:
            inventory_item_id = uuid.UUID(
                str(entry.get("inventory_item_id"))
            )
        except (ValueError, TypeError, AttributeError):
            raise ValueError("Invalid inventory item ID")

        if not inventory_item_id:
            raise ValueError("Inventory item ID is required")

        requested_quantity = parse_quantity(
            entry.get("requested_quantity"),
            "Requested quantity"
        )

        notes = entry.get("notes")

        if notes is not None:
            if not isinstance(notes, str):
                raise ValueError("Invalid item notes")

            if len(notes) > 500:
                raise ValueError("Item notes cannot exceed 500 characters")

        if str(inventory_item_id) in seen_item_ids:
            raise ValueError(
                "Duplicate inventory items are not allowed"
            )

        seen_item_ids.add(str(inventory_item_id))

        item = InventoryItem.query.filter_by(
            id=inventory_item_id,
            business_id=business.id,
            is_active=True,
        ).first()

        if not item:
            raise ValueError(
                "One or more inventory items are invalid or inactive"
            )

        prepared_items.append({
            "item": item,
            "requested_quantity": requested_quantity,
            "notes": notes.strip() if notes and notes.strip() else None,
        })

    stock_request = StockRequest(
        business_id=business.id,
        service_job_id=service_job.id,
        technician_id=technician.id,
        status="pending",
        request_notes=(
            request_notes.strip()
            if request_notes and request_notes.strip()
            else None
        ),
    )

    db.session.add(stock_request)
    db.session.flush()

    for entry in prepared_items:
        item = entry["item"]

        db.session.add(
            StockRequestItem(
                stock_request_id=stock_request.id,
                inventory_item_id=item.id,
                requested_quantity=entry["requested_quantity"],
                approved_quantity=Decimal("0.00"),
                issued_quantity=Decimal("0.00"),
                unit_cost_snapshot=item.purchase_price,
                notes=entry["notes"],
            )
        )

    db.session.commit()

    return load_stock_request(stock_request.id, business)


def list_technician_stock_requests(business, technician):
    rows = (
        StockRequest.query
        .filter_by(
            business_id=business.id,
            technician_id=technician.id,
        )
        .order_by(StockRequest.created_at.desc())
        .all()
    )

    return [
        serialize_stock_request(row)
        for row in rows
    ]


def list_business_stock_requests(
    business,
    status=None,
    page=1,
    per_page=20
):
    query = StockRequest.query.filter_by(
        business_id=business.id
    )

    if status:
        allowed_statuses = {
            "pending",
            "approved",
            "rejected",
        }

        if status not in allowed_statuses:
            raise ValueError("Invalid stock request status")

        query = query.filter(
            StockRequest.status == status
        )

    pagination = (
        query
        .order_by(StockRequest.created_at.desc())
        .paginate(
            page=page,
            per_page=per_page,
            error_out=False
        )
    )

    return {
        "items": [
            serialize_stock_request(row)
            for row in pagination.items
        ],
        "pagination": {
            "page": pagination.page,
            "per_page": pagination.per_page,
            "total": pagination.total,
            "total_pages": pagination.pages,
        }
    }


def get_technician_stock_request(
    request_id,
    business,
    technician
):
    stock_request = load_stock_request(
        request_id,
        business
    )

    if not stock_request:
        return None

    if stock_request.technician_id != technician.id:
        return None

    return serialize_stock_request(stock_request)


def review_stock_request(
    request_id,
    business,
    reviewer,
    data
):
    review_notes = data.get("review_notes")
    raw_items = data.get("items")

    if review_notes is not None:
        if not isinstance(review_notes, str):
            raise ValueError("Invalid review notes")

        if len(review_notes) > 2000:
            raise ValueError("Review notes cannot exceed 2000 characters")

    if not isinstance(raw_items, list):
        raise ValueError("Review items must be a list")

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

    if stock_request.status != "pending":
        raise ValueError(
            "Only pending stock requests can be reviewed"
        )

    request_items = (
        StockRequestItem.query
        .filter_by(stock_request_id=stock_request.id)
        .with_for_update()
        .all()
    )

    if not request_items:
        raise ValueError("Stock request has no items")

    request_items_by_id = {
        str(item.id): item
        for item in request_items
    }

    if len(raw_items) != len(request_items):
        raise ValueError(
            "Review must include every requested item exactly once"
        )

    seen_ids = set()
    prepared_reviews = []

    for entry in raw_items:
        if not isinstance(entry, dict):
            raise ValueError("Each review item must be an object")

        request_item_id = entry.get("stock_request_item_id")

        if not request_item_id:
            raise ValueError("Stock request item ID is required")

        key = str(request_item_id)

        if key in seen_ids:
            raise ValueError("Duplicate review items are not allowed")

        seen_ids.add(key)

        request_item = request_items_by_id.get(key)

        if not request_item:
            raise ValueError(
                "Review contains an item that does not belong to this request"
            )

        approved_quantity = parse_quantity(
            entry.get("approved_quantity"),
            "Approved quantity",
            allow_zero=True
        )

        if approved_quantity > request_item.requested_quantity:
            raise ValueError(
                "Approved quantity cannot exceed requested quantity"
            )

        prepared_reviews.append(
            (request_item, approved_quantity)
        )

    if seen_ids != set(request_items_by_id.keys()):
        raise ValueError(
            "Review must include every requested item exactly once"
        )

    any_approved = False

    for request_item, approved_quantity in prepared_reviews:
        request_item.approved_quantity = approved_quantity

        if approved_quantity > 0:
            any_approved = True

    # All-zero quantities mean rejected.
    # Any positive quantity means approved, including partial approval.
    stock_request.status = (
        "approved" if any_approved else "rejected"
    )

    stock_request.review_notes = (
        review_notes.strip()
        if review_notes and review_notes.strip()
        else None
    )

    from datetime import datetime, timezone

    stock_request.reviewed_by = reviewer.id
    stock_request.reviewed_at = datetime.now(timezone.utc)

    db.session.commit()

    return load_stock_request(stock_request.id, business)
