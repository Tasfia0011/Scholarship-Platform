"""Form readers that check the input, shared lists, and two small page helpers."""
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from flask import abort, redirect, request, url_for

DEGREE_LEVELS = ["Undergraduate", "Masters", "PhD"]
GENDERS = ["Male", "Female", "Other"]
FUNDING_TYPES = ["Fully Funded", "Partially Funded"]
EVENT_TYPES = ["Scholarship Fair", "Webinar", "Seminar"]
TEST_TYPES = ["IELTS", "TOEFL iBT", "PTE Academic", "Duolingo"]


class FormError(Exception):
    """Raised for bad user input; app.py turns it into a message."""


def text(name, label=None, required=False, maxlen=255, source=None):
    value = (source or request.form).get(name, "").strip()
    if required and not value:
        raise FormError(f"{label or name} is required.")
    if len(value) > maxlen:
        raise FormError(f"{label or name} can be at most {maxlen} characters.")
    return value or None


def number(name, label, low, high, required=False, whole=False, places=2):
    raw = request.form.get(name, "").strip()
    if not raw:
        if required:
            raise FormError(f"{label} is required.")
        return None
    try:
        value = int(raw) if whole else Decimal(raw)
        if not low <= value <= high:
            raise FormError(f"{label} must be between {low} and {high}.")
        if not whole and value.as_tuple().exponent < -places:
            raise FormError(f"{label} can have at most {places} decimal places.")
    except (ValueError, InvalidOperation):
        raise FormError(f"{label} must be a number.")
    return value


def date_value(name, label, required=False, with_time=False):
    raw = request.form.get(name, "").strip()
    if not raw:
        if required:
            raise FormError(f"{label} is required.")
        return None
    try:
        parsed = datetime.fromisoformat(raw) if with_time else date.fromisoformat(raw)
    except ValueError:
        raise FormError(f"{label} is not a valid date.")
    if parsed.year < 1900 or parsed.year > 2100:
        raise FormError(f"{label} is out of range.")
    return parsed


def choice(name, label, options, required=False):
    value = request.form.get(name, "").strip()
    if not value and not required:
        return None
    if value not in options:
        raise FormError(f"Choose a valid {label.lower()}.")
    return value


def web_link(name, label):
    value = text(name, label, maxlen=500)
    if value and not value.lower().startswith(("http://", "https://")):
        raise FormError(f"{label} must start with http:// or https://")
    return value


def or_404(row):
    if row is None:
        abort(404)
    return row


def back(fallback="public.home"):
    """Return to the page the form was on (same site only)."""
    ref = request.referrer
    if ref and ref.startswith(request.host_url):
        return redirect(ref)
    return redirect(url_for(fallback))
