from flask import Blueprint, jsonify
from sqlalchemy import text

from app.extensions import db

health_bp = Blueprint("health", __name__)


@health_bp.route("/health", methods=["GET"])
def health_check():

    try:
        db.session.execute(text("SELECT 1"))

        return jsonify({
            "success": True,
            "service": "BizPilot AI API",
            "database": "connected",
            "status": "healthy"
        }), 200

    except Exception:
        db.session.rollback()

        return jsonify({
            "success": False,
            "service": "BizPilot AI API",
            "database": "disconnected",
            "status": "unhealthy"
        }), 503