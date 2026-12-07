
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.extensions import db


DEFAULT_SERVICE_CONFIGURATION = {
    "default_service_mode": "workshop",
    "appointment_slot_minutes": 60,
    "allow_same_day_booking": True,
    "require_appointment_for_on_site": True,
}


def serialize_business_settings(business):
    configuration = dict(
        business.service_configuration
        or DEFAULT_SERVICE_CONFIGURATION
    )

    return {
        "business_id": str(business.id),
        "business_name": business.business_name,
        "business_type": business.business_type,
        "supports_workshop": business.supports_workshop,
        "supports_on_site": business.supports_on_site,
        "timezone": business.timezone or "Asia/Kolkata",
        "service_configuration": configuration,
    }


def update_business_service_settings(business, data):
    if not isinstance(data, dict):
        raise ValueError("Request body must be a JSON object")

    supports_workshop = data.get(
        "supports_workshop",
        business.supports_workshop,
    )
    supports_on_site = data.get(
        "supports_on_site",
        business.supports_on_site,
    )

    if not isinstance(supports_workshop, bool):
        raise ValueError("supports_workshop must be true or false")

    if not isinstance(supports_on_site, bool):
        raise ValueError("supports_on_site must be true or false")

    if not supports_workshop and not supports_on_site:
        raise ValueError(
            "At least one service mode must be enabled"
        )

    configuration = dict(
        business.service_configuration
        or DEFAULT_SERVICE_CONFIGURATION
    )

    incoming_configuration = data.get("service_configuration", {})

    if not isinstance(incoming_configuration, dict):
        raise ValueError("service_configuration must be a JSON object")

    allowed_keys = {
        "default_service_mode",
        "appointment_slot_minutes",
        "allow_same_day_booking",
        "require_appointment_for_on_site",
    }

    unknown_keys = set(incoming_configuration) - allowed_keys

    if unknown_keys:
        raise ValueError(
            "Unsupported service configuration keys: "
            + ", ".join(sorted(unknown_keys))
        )

    configuration.update(incoming_configuration)

    default_mode = configuration.get("default_service_mode")

    if default_mode not in {"workshop", "on_site"}:
        raise ValueError(
            "default_service_mode must be workshop or on_site"
        )

    if default_mode == "workshop" and not supports_workshop:
        raise ValueError(
            "The default workshop mode is disabled for this business"
        )

    if default_mode == "on_site" and not supports_on_site:
        raise ValueError(
            "The default on-site mode is disabled for this business"
        )

    slot_minutes = configuration.get("appointment_slot_minutes")

    if (
        isinstance(slot_minutes, bool)
        or not isinstance(slot_minutes, int)
        or slot_minutes < 15
        or slot_minutes > 480
        or slot_minutes % 15 != 0
    ):
        raise ValueError(
            "appointment_slot_minutes must be a multiple of 15 "
            "between 15 and 480"
        )

    for key in (
        "allow_same_day_booking",
        "require_appointment_for_on_site",
    ):
        if not isinstance(configuration.get(key), bool):
            raise ValueError(f"{key} must be true or false")

    timezone_name = data.get("timezone", business.timezone or "Asia/Kolkata")

    if not isinstance(timezone_name, str) or not timezone_name.strip():
        raise ValueError("A valid timezone is required")

    timezone_name = timezone_name.strip()

    try:
        ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValueError("Invalid timezone")

    business.supports_workshop = supports_workshop
    business.supports_on_site = supports_on_site
    business.service_configuration = configuration
    business.timezone = timezone_name

    db.session.commit()

    return serialize_business_settings(business)


def get_business_service_settings(business):
    configuration = dict(
        DEFAULT_SERVICE_CONFIGURATION
    )
    configuration.update(
        business.service_configuration or {}
    )

    # Keep the returned defaults consistent with enabled modes.
    if (
        configuration["default_service_mode"] == "workshop"
        and not business.supports_workshop
    ):
        configuration["default_service_mode"] = "on_site"

    if (
        configuration["default_service_mode"] == "on_site"
        and not business.supports_on_site
    ):
        configuration["default_service_mode"] = "workshop"

    result = serialize_business_settings(business)
    result["service_configuration"] = configuration

    return result
