"""Scholarship Portal. Run:  python app.py   then open http://127.0.0.1:5000"""
import os
import secrets

import pymysql
from flask import Flask

import config
import errors
import filters
from db import close_db
from helpers import FormError
from routes.applications import bp as applications_bp
from routes.public import bp as public_bp
from routes.staff import bp as staff_bp
from routes.student import bp as student_bp
from security import before_every_request, csrf_token

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def load_secret_key():
    path = os.path.join(BASE_DIR, ".secret_key")
    if not os.path.exists(path):
        with open(path, "w") as f:
            f.write(secrets.token_hex(32))
    with open(path) as f:
        return f.read().strip()


def add_settings(app):
    app.config.update(
        SECRET_KEY=load_secret_key(),
        MAX_CONTENT_LENGTH=config.MAX_UPLOAD_MB * 1024 * 1024,
        UPLOAD_DIR=os.path.join(BASE_DIR, "uploads"),
        SESSION_COOKIE_SAMESITE="Lax",
    )


def add_pages(app):
    for blueprint in (public_bp, student_bp, applications_bp, staff_bp):
        app.register_blueprint(blueprint)


def add_template_tools(app):
    app.jinja_env.globals["csrf_token"] = csrf_token
    for function in (filters.day, filters.moment, filters.initials, filters.tone, filters.money):
        app.add_template_filter(function)


def add_error_pages(app):
    app.register_error_handler(FormError, errors.form_error)
    for database_error in (pymysql.err.OperationalError, pymysql.err.IntegrityError,
                           pymysql.err.DataError, pymysql.err.ProgrammingError):
        app.register_error_handler(database_error, errors.database_error)
    for code in (400, 403, 404, 413):
        app.register_error_handler(code, errors.http_error)


def create_app():
    app = Flask(__name__)
    add_settings(app)
    app.teardown_appcontext(close_db)
    app.before_request(before_every_request)
    add_pages(app)
    add_template_tools(app)
    add_error_pages(app)
    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
