
from sqlalchemy import or_

from app.extensions import db
from app.models import User, BusinessMember, TechnicianSkill,ServiceJob


def serialize_technician(user, membership, skills=None):
    return {
        "id": str(user.id),
        "full_name": user.full_name,
        "email": user.email,
        "phone": user.phone,
        "is_active": user.is_active,
        "membership_id": str(membership.id),
        "membership_active": membership.is_active,
        "role": membership.role,
        "skills": skills if skills is not None else [],
        "created_at": (
            membership.created_at.isoformat()
            if getattr(membership, "created_at", None)
            else None
        ),
    }


def get_technician_skills(business_id, user_id):
    records = TechnicianSkill.query.filter_by(
        business_id=business_id,
        user_id=user_id,
    ).order_by(TechnicianSkill.skill_name.asc()).all()

    return [
        {
            "id": str(item.id),
            "skill_name": item.skill_name,
        }
        for item in records
    ]


def list_business_technicians(business, search="", include_inactive=False):
    query = (
        db.session.query(User, BusinessMember)
        .join(BusinessMember, BusinessMember.user_id == User.id)
        .filter(
            BusinessMember.business_id == business.id,
            BusinessMember.role == "technician",
        )
    )

    if not include_inactive:
        query = query.filter(
            BusinessMember.is_active.is_(True),
            User.is_active.is_(True),
        )

    if search:
        if not isinstance(search, str):
            raise ValueError("Invalid search value")

        search = search.strip()

        if len(search) > 100:
            raise ValueError("Search text is too long")

        if search:
            pattern = f"%{search}%"
            query = query.filter(
                or_(
                    User.full_name.ilike(pattern),
                    User.email.ilike(pattern),
                    User.phone.ilike(pattern),
                )
            )

    records = query.order_by(User.full_name.asc()).all()

    return [
        serialize_technician(
            user,
            membership,
            get_technician_skills(business.id, user.id),
        )
        for user, membership in records
    ]


def add_business_technician(business, data):
    if not isinstance(data, dict):
        raise ValueError("Request body must be a JSON object")

    email = data.get("email")

    if not isinstance(email, str) or not email.strip():
        raise ValueError("Technician email is required")

    email = email.strip().lower()

    user = User.query.filter(
        db.func.lower(User.email) == email
    ).first()

    if not user:
        raise LookupError(
            "No BizPilot account exists with this email. "
            "Create the user account first."
        )

    if not user.is_active:
        raise ValueError("This user account is inactive")

    membership = BusinessMember.query.filter_by(
        business_id=business.id,
        user_id=user.id,
    ).first()

    if membership:
        if membership.role != "technician":
            raise ValueError(
                "This user already has a membership with another role. "
                "A separate role-change process is required."
            )

        if membership.is_active:
            raise ValueError(
                "This user is already an active technician"
            )

        membership.is_active = True

    else:
        membership = BusinessMember(
            business_id=business.id,
            user_id=user.id,
            role="technician",
            is_active=True,
        )
        db.session.add(membership)

    db.session.flush()

    skills = data.get("skills", [])

    if not isinstance(skills, list):
        raise ValueError("Skills must be an array")

    if len(skills) > 50:
        raise ValueError("Maximum 50 skills are allowed")

    for skill in skills:
        add_technician_skill(
            business.id,
            user.id,
            skill,
        )

    db.session.commit()

    return serialize_technician(
        user,
        membership,
        get_technician_skills(business.id, user.id),
    )


def update_technician_membership(business, user_id, data):

    if data["is_active"] is False:
        active_jobs = ServiceJob.query.filter(
            ServiceJob.business_id == business.id,
            ServiceJob.assigned_technician_id == user_id,
            ServiceJob.status.notin_({
                "delivered",
                "cancelled",
            }),
        ).count()

        if active_jobs:
            raise ValueError(
                f"This technician has {active_jobs} active assigned jobs. "
                "Reassign those jobs before deactivating the technician."
            )
    if not isinstance(data, dict):
        raise ValueError("Request body must be a JSON object")

    membership = BusinessMember.query.filter_by(
        business_id=business.id,
        user_id=user_id,
        role="technician",
    ).first()

    if not membership:
        raise LookupError("Technician not found")

    if "is_active" in data:
        if not isinstance(data["is_active"], bool):
            raise ValueError("is_active must be true or false")

        membership.is_active = data["is_active"]

    db.session.commit()

    return membership


def add_technician_skill(business_id, user_id, skill_name):
    if not isinstance(skill_name, str):
        raise ValueError("Skill name must be text")

    skill_name = skill_name.strip()

    if not skill_name or len(skill_name) > 100:
        raise ValueError("Skill name must be between 1 and 100 characters")

    normalized = skill_name.casefold()

    existing_skills = TechnicianSkill.query.filter_by(
        business_id=business_id,
        user_id=user_id,
    ).all()

    for existing in existing_skills:
        if existing.skill_name.casefold() == normalized:
            return existing

    skill = TechnicianSkill(
        business_id=business_id,
        user_id=user_id,
        skill_name=skill_name,
    )

    db.session.add(skill)
    db.session.flush()

    return skill


def add_technician_skills(business, user_id, data):
    if not isinstance(data, dict):
        raise ValueError("Request body must be a JSON object")

    skills = data.get("skills")

    if not isinstance(skills, list):
        raise ValueError("Skills must be an array")

    if len(skills) > 50:
        raise ValueError("Maximum 50 skills are allowed")

    membership = BusinessMember.query.filter_by(
        business_id=business.id,
        user_id=user_id,
        role="technician",
        is_active=True,
    ).first()

    if not membership:
        raise LookupError("Active technician not found")

    for skill_name in skills:
        add_technician_skill(
            business.id,
            user_id,
            skill_name,
        )

    db.session.commit()

    return get_technician_skills(business.id, user_id)


def remove_technician_skill(business, user_id, skill_id):
    skill = TechnicianSkill.query.filter_by(
        id=skill_id,
        business_id=business.id,
        user_id=user_id,
    ).first()

    if not skill:
        raise LookupError("Technician skill not found")

    db.session.delete(skill)
    db.session.commit()

    return True


def get_technician_detail(business, user_id):
    result = (
        db.session.query(User, BusinessMember)
        .join(BusinessMember, BusinessMember.user_id == User.id)
        .filter(
            BusinessMember.business_id == business.id,
            BusinessMember.user_id == user_id,
            BusinessMember.role == "technician",
        )
        .first()
    )

    if not result:
        raise LookupError("Technician not found")

    user, membership = result

    return serialize_technician(
        user,
        membership,
        get_technician_skills(business.id, user.id),
    )
