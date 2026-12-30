"""What the user sees when something goes wrong."""
from flask import flash, g, render_template, request

import config
from helpers import FormError, back

SETUP_CODES = (1054, 1146, 1049, 1045, 2003, 2013)

DB_MESSAGES = {
    1451: "This cannot be removed because other records still use it.",
    1452: "One of the choices does not exist. Pick from the list.",
    4025: "One of the numbers is outside its allowed range.",
    3819: "One of the numbers is outside its allowed range.",
    1048: "A required field was left empty.",
    1406: "One of the values is too long.",
    1264: "One of the numbers is out of range.",
    1265: "One of the values is in the wrong format.",
    1366: "One of the values is in the wrong format.",
    1292: "One of the dates is in the wrong format.",
}


def explain_db_error(error):
    code = error.args[0] if error.args else None
    detail = str(error.args[1]) if len(error.args) > 1 else str(error)
    if code == 1062 and "email" in detail:
        return "That email already has an account. Log in instead."
    if code == 1062 and "username" in detail:
        return "That username is taken. Choose another one."
    if code == 1062:
        return "That value is already used. Choose a different one."
    return DB_MESSAGES.get(code, f"The database rejected that change (error {code}): {detail}")


def form_error(error):
    flash(str(error), "error")
    return back()


def database_error(error):
    message = explain_db_error(error)
    database_not_ready = error.args and error.args[0] in SETUP_CODES
    if database_not_ready or request.method == "GET":
        return render_template("db_error.html", detail=message), 500
    flash(message, "error")
    return back()


def http_error(error):
    g.setdefault("student", None)
    message = error.description
    if error.code == 413:
        message = f"That file is larger than {config.MAX_UPLOAD_MB} MB."
    return render_template("error.html", code=error.code, message=message), error.code
