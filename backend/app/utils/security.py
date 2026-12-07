
import re

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)


def hash_password(password):

    return generate_password_hash(
        password,
        method="scrypt"
    )


def verify_password(password_hash, password):

    return check_password_hash(
        password_hash,
        password
    )


def normalize_email(email):

    if not email:
        return None

    return email.strip().lower()


def normalize_phone(phone):

    if not phone:
        return None

    cleaned = re.sub(r"[\s()-]", "", phone.strip())

    if cleaned.startswith("+"):
        digits = cleaned[1:]
    else:
        digits = cleaned

    if not digits.isdigit() or not 7 <= len(digits) <= 15:
        raise ValueError("Invalid phone number")

    return cleaned


def validate_password(password):

    if not isinstance(password, str):
        return False

    if len(password) < 10 or len(password) > 128:
        return False

    if not re.search(r"[A-Z]", password):
        return False

    if not re.search(r"[a-z]", password):
        return False

    if not re.search(r"\d", password):
        return False

    return True
