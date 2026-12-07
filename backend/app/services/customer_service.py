
from sqlalchemy import or_

from app.extensions import db
from app.models import Customer

from app.utils.security import (
    normalize_email,
    normalize_phone
)


def serialize_customer(customer):

    return {
        "id": str(customer.id),
        "business_id": str(customer.business_id),
        "customer_name": customer.customer_name,
        "phone": customer.phone,
        "email": customer.email,
        "address": customer.address,
        "notes": customer.notes,
        "is_active": customer.is_active,
        "created_by": str(customer.created_by),
        "created_at": (
            customer.created_at.isoformat()
            if customer.created_at else None
        ),
        "updated_at": (
            customer.updated_at.isoformat()
            if customer.updated_at else None
        )
    }


def create_customer(data, business, user):

    customer_name = data.get(
        "customer_name", ""
    )

    if not isinstance(customer_name, str):
        raise ValueError("Invalid customer name")

    customer_name = customer_name.strip()

    if not customer_name:
        raise ValueError("Customer name is required")

    if len(customer_name) > 150:
        raise ValueError("Customer name is too long")

    phone = normalize_phone(data.get("phone"))
    email = normalize_email(data.get("email"))

    address = data.get("address")
    notes = data.get("notes")

    if address is not None and not isinstance(address, str):
        raise ValueError("Invalid address")

    if notes is not None and not isinstance(notes, str):
        raise ValueError("Invalid notes")

    if address and len(address) > 5000:
        raise ValueError("Address is too long")

    if notes and len(notes) > 5000:
        raise ValueError("Notes are too long")

    if email and len(email) > 150:
        raise ValueError("Email address is too long")

    # Prevent duplicate active phone numbers
    # within the same business.

    if phone:

        existing = Customer.query.filter_by(
            business_id=business.id,
            phone=phone,
            is_active=True
        ).first()

        if existing:
            raise ValueError(
                "Customer with this phone number already exists"
            )

    customer = Customer(
        business_id=business.id,
        customer_name=customer_name,
        phone=phone,
        email=email,
        address=address.strip() if address else None,
        notes=notes.strip() if notes else None,
        created_by=user.id,
        is_active=True
    )

    db.session.add(customer)
    db.session.commit()

    return customer


def get_customers(
    business,
    search=None,
    page=1,
    per_page=10,
    status="active"
):

    query = Customer.query.filter_by(
        business_id=business.id
    )

    if status == "active":
        query = query.filter_by(is_active=True)

    elif status == "inactive":
        query = query.filter_by(is_active=False)

    elif status != "all":
        raise ValueError("Invalid customer status")

    if search:

        search = search.strip()

        if search:

            pattern = f"%{search}%"

            query = query.filter(
                or_(
                    Customer.customer_name.ilike(pattern),
                    Customer.phone.ilike(pattern),
                    Customer.email.ilike(pattern)
                )
            )

    total = query.count()

    customers = (
        query
        .order_by(Customer.created_at.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )

    return {
        "customers": [
            serialize_customer(customer)
            for customer in customers
        ],
        "pagination": {
            "page": page,
            "per_page": per_page,
            "total": total,
            "pages": (total + per_page - 1) // per_page
        }
    }


def get_customer_by_id(customer_id, business):

    customer = Customer.query.filter_by(
        id=customer_id,
        business_id=business.id
    ).first()

    if not customer:
        return None

    return customer


def update_customer(customer, data):

    if "customer_name" in data:

        name = data["customer_name"]

        if not isinstance(name, str):
            raise ValueError("Invalid customer name")

        name = name.strip()

        if not name or len(name) > 150:
            raise ValueError("Invalid customer name")

        customer.customer_name = name

    if "phone" in data:

        phone = normalize_phone(data["phone"])

        if phone and Customer.query.filter(
            Customer.business_id == customer.business_id,
            Customer.phone == phone,
            Customer.is_active.is_(True),
            Customer.id != customer.id
        ).first():

            raise ValueError(
                "Another active customer already uses this phone"
            )

        customer.phone = phone

    if "email" in data:

        email = normalize_email(data["email"])

        if email and len(email) > 150:
            raise ValueError("Email address is too long")

        customer.email = email

    if "address" in data:

        address = data["address"]

        if address is not None and not isinstance(address, str):
            raise ValueError("Invalid address")

        if address and len(address) > 5000:
            raise ValueError("Address is too long")

        customer.address = address.strip() if address else None

    if "notes" in data:

        notes = data["notes"]

        if notes is not None and not isinstance(notes, str):
            raise ValueError("Invalid notes")

        if notes and len(notes) > 5000:
            raise ValueError("Notes are too long")

        customer.notes = notes.strip() if notes else None

    db.session.commit()

    return customer


def deactivate_customer(customer):

    customer.is_active = False

    db.session.commit()

    return customer
