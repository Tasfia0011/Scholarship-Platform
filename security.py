"""Who is logged in, the CSRF check, the login gate and the two login decorators."""
import secrets
from functools import wraps

from flask import abort, flash, g, redirect, request, session, url_for

from db import query_one

OPEN_PAGES = {"student.login", "student.register", "staff.login", None}


def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(16)
    return session["csrf_token"]


def check_csrf():
    sent = request.form.get("csrf_token", "")
    if not secrets.compare_digest(sent, session.get("csrf_token", "-")):
        abort(400, "This form expired. Reload the page and try again.")


def load_student():
    g.student = None
    if session.get("student_id"):
        g.student = query_one("SELECT * FROM v_student WHERE student_id=%s", (session["student_id"],))


def login_gate():
    if g.student or session.get("is_staff") or request.endpoint in OPEN_PAGES:
        return None
    flash("Log in or create an account to use the portal.", "info")
    page = request.full_path.rstrip("?") if request.method == "GET" else None
    return redirect(url_for("student.login", next=page))


def before_every_request():
    if request.endpoint == "static":
        return None
    if request.method == "POST":
        check_csrf()
    load_student()
    return login_gate()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.student is None:
            return redirect(url_for("student.login"))
        return view(*args, **kwargs)
    return wrapped


def staff_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("is_staff"):
            return redirect(url_for("staff.login"))
        return view(*args, **kwargs)
    return wrapped
