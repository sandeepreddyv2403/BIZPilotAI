
from flask import Blueprint, request, jsonify, g, current_app
import uuid
from app.extensions import db
from app.models import ServiceJob, User, BusinessMember
from app.middleware.auth_required import business_required
from app.services.service_job_service import serialize_job


service_job_assignment_bp = Blueprint(
    "service_job_assignment",
    __name__,
    url_prefix="/api/v1/service-jobs",
)


@service_job_assignment_bp.route(
    "/<uuid:job_id>/assignment",
    methods=["PATCH"],
)
@business_required(allowed_roles=["owner", "manager"])
def assign_service_job(job_id):
    try:
        data = request.get_json(silent=True) or {}

        if "technician_id" not in data:
            return jsonify({
                "success": False,
                "message": "technician_id is required. Use null to unassign.",
            }), 400

        business = g.current_business

        job = ServiceJob.query.filter_by(
            id=job_id,
            business_id=business.id,
        ).with_for_update().first()

        if not job:
            return jsonify({
                "success": False,
                "message": "Service job not found",
            }), 404

        technician_id = data["technician_id"]

        if technician_id is None:
            job.assigned_technician_id = None
        else:
            technician = (
                User.query
                .join(
                    BusinessMember,
                    BusinessMember.user_id == User.id,
                )
                .filter(
                    User.id == technician_id,
                    User.is_active.is_(True),
                    BusinessMember.business_id == business.id,
                    BusinessMember.is_active.is_(True),
                    BusinessMember.role == "technician",
                )
                .first()
            )

            if not technician:
                return jsonify({
                    "success": False,
                    "message": "Active technician not found in this business",
                }), 400

            if job.status in {"delivered", "cancelled"}:
                return jsonify({
                    "success": False,
                    "message": "Completed or cancelled jobs cannot be assigned",
                }), 400

            job.assigned_technician_id = technician.id

        db.session.commit()

        return jsonify({
            "success": True,
            "message": (
                "Technician assignment updated"
                if job.assigned_technician_id
                else "Technician unassigned"
            ),
            "data": serialize_job(job),
        }), 200

    except Exception:
        db.session.rollback()

        current_app.logger.exception(
            "Service job assignment failed"
        )

        return jsonify({
            "success": False,
            "message": "Unable to update technician assignment",
        }), 500


# --------------------------------------------------
# SMART TECHNICIAN SUGGESTIONS
# --------------------------------------------------

from math import radians, sin, cos, asin, sqrt
from sqlalchemy import func
from app.models import TechnicianSkill, TechnicianLiveLocation


def _distance_km(lat1, lon1, lat2, lon2):
    """Return great-circle distance between two GPS coordinates."""
    radius_km = 6371.0
    d_lat = radians(float(lat2) - float(lat1))
    d_lon = radians(float(lon2) - float(lon1))
    a = (
        sin(d_lat / 2) ** 2
        + cos(radians(float(lat1)))
        * cos(radians(float(lat2)))
        * sin(d_lon / 2) ** 2
    )
    return 2 * radius_km * asin(sqrt(min(1.0, a)))


@service_job_assignment_bp.route(
    "/<uuid:job_id>/assignment/suggestions",
    methods=["GET"],
)
@business_required(allowed_roles=["owner", "manager"])
def suggest_service_job_technicians(job_id):
    """
    Return ranked technician recommendations without assigning anyone.

    Ranking uses:
      - matching TechnicianSkill entries
      - current non-terminal service-job workload
      - distance to the job, when both sides have usable GPS coordinates

    This endpoint is advisory only. A manager must explicitly confirm
    an assignment through PATCH /<job_id>/assignment.
    """
    try:
        business = g.current_business

        job = ServiceJob.query.filter_by(
            id=job_id,
            business_id=business.id,
        ).first()

        if not job:
            return jsonify({
                "success": False,
                "message": "Service job not found",
            }), 404

        if job.status in {"delivered", "cancelled"}:
            return jsonify({
                "success": False,
                "message": "Completed or cancelled jobs do not need assignment suggestions",
            }), 400

        technicians = (
            User.query
            .join(BusinessMember, BusinessMember.user_id == User.id)
            .filter(
                User.is_active.is_(True),
                BusinessMember.business_id == business.id,
                BusinessMember.is_active.is_(True),
                BusinessMember.role == "technician",
            )
            .order_by(User.full_name.asc())
            .all()
        )

        job_terms = {
            str(value).strip().lower()
            for value in (job.job_category, job.device_type)
            if value and str(value).strip()
        }

        # A service category label, when configured, is also useful for matching.
        if getattr(job, "service_category", None):
            category_name = getattr(job.service_category, "name", None)
            if category_name:
                job_terms.add(category_name.strip().lower())

        ranked = []

        for technician in technicians:
            skills = [
                row.skill_name
                for row in TechnicianSkill.query.filter_by(
                    business_id=business.id,
                    user_id=technician.id,
                ).all()
            ]

            normalized_skills = [skill.strip().lower() for skill in skills]
            matched_skills = [
                skill for skill in skills
                if any(
                    term in skill.strip().lower()
                    or skill.strip().lower() in term
                    for term in job_terms
                )
            ]

            workload = ServiceJob.query.filter(
                ServiceJob.business_id == business.id,
                ServiceJob.assigned_technician_id == technician.id,
                ServiceJob.status.notin_(["delivered", "cancelled"]),
            ).count()

            # If the job is already assigned to this technician, don't count
            # the current job as an additional workload item.
            if job.assigned_technician_id == technician.id and workload > 0:
                workload = max(0, workload - 1)

            score = 55.0
            reasons = []

            if matched_skills:
                score += 35.0
                reasons.append(
                    "Skill match: " + ", ".join(matched_skills[:3])
                )
            elif normalized_skills:
                reasons.append("No direct skill match found")
            else:
                reasons.append("No skills have been recorded yet")

            if workload == 0:
                score += 10.0
                reasons.append("No active jobs currently assigned")
            elif workload <= 2:
                score += 4.0
                reasons.append(f"Light workload: {workload} active job(s)")
            elif workload <= 5:
                score -= 8.0
                reasons.append(f"Moderate workload: {workload} active job(s)")
            else:
                score -= min(25.0, 10.0 + (workload - 5) * 3.0)
                reasons.append(f"High workload: {workload} active job(s)")

            distance_km = None
            if (
                job.service_latitude is not None
                and job.service_longitude is not None
            ):
                live_location = (
                    TechnicianLiveLocation.query
                    .filter_by(
                        business_id=business.id,
                        technician_id=technician.id,
                        is_tracking=True,
                    )
                    .order_by(
                        TechnicianLiveLocation.last_updated_at.desc()
                    )
                    .first()
                )

                if live_location:
                    distance_km = round(
                        _distance_km(
                            job.service_latitude,
                            job.service_longitude,
                            live_location.latitude,
                            live_location.longitude,
                        ),
                        2,
                    )

                    # Distance is a small tie-breaker, not a substitute for
                    # skills or workload. It is only applied when location data exists.
                    score += max(-10.0, 8.0 - (distance_km * 0.5))
                    reasons.append(
                        f"Last tracked location is {distance_km} km from the job"
                    )

            score = round(max(0.0, min(100.0, score)), 1)

            ranked.append({
                "technician_id": str(technician.id),
                "technician_name": technician.full_name,
                "skills": skills,
                "matched_skills": matched_skills,
                "active_job_count": workload,
                "distance_km": distance_km,
                "recommendation_score": score,
                "recommendation_reasons": reasons,
                "is_currently_assigned": (
                    job.assigned_technician_id == technician.id
                ),
            })

        ranked.sort(
            key=lambda item: (
                -item["recommendation_score"],
                item["active_job_count"],
                item["technician_name"].lower(),
            )
        )

        return jsonify({
            "success": True,
            "message": "Technician suggestions generated. No assignment was changed.",
            "data": {
                "service_job_id": str(job.id),
                "job_number": job.job_number,
                "job_category": job.job_category,
                "device_type": job.device_type,
                "priority": job.priority,
                "suggestions": ranked[:20],
                "assignment_requires_manager_confirmation": True,
            },
        }), 200

    except Exception:
        db.session.rollback()
        current_app.logger.exception(
            "Smart technician suggestions failed"
        )
        return jsonify({
            "success": False,
            "message": "Unable to generate technician suggestions",
        }), 500
