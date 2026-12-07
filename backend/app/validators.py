"""Small helpers for reading and checking JSON request bodies."""
import math
import re

from email_validator import validate_email, EmailNotValidError
from flask import request


def json_body():
    """The request's JSON body as a dict ({} if it is missing or not an object)."""
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def text(data, key):
    """A string field from the body ('' if missing or not a string)."""
    value = data.get(key)
    return value if isinstance(value, str) else ""


def to_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def to_float(value):
    """A finite number from a JSON number or numeric string, otherwise None."""
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def clean_email(value):
    """Return the normalised lowercase email, or None if it is not a valid address."""
    value = (value or "").strip()
    if not value or len(value) > 120:
        return None
    try:
        return validate_email(value, check_deliverability=False).normalized.lower()
    except EmailNotValidError:
        return None


def password_error(password):
    """Return a message if the password is too weak, otherwise None."""
    if not 8 <= len(password) <= 128:
        return "Password must be between 8 and 128 characters."
    if not (re.search(r"[A-Za-z]", password) and re.search(r"\d", password)):
        return "Password must contain at least one letter and one number."
    return None
