"""Accounts, profile, wishlist, reviews and eligibility check pages."""
import re
from datetime import date

import pymysql
from flask import Blueprint, current_app, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from db import execute, query, query_one, transaction
from eligibility import evaluate, run_check
from errors import explain_db_error
from helpers import DEGREE_LEVELS, GENDERS, TEST_TYPES, FormError, back, choice, date_value, number, or_404, text
from security import login_required

bp = Blueprint("student", __name__)


def read_profile():
    data = {
        "first_name": text("first_name", "First name", True, 100),
        "last_name": text("last_name", "Last name", True, 100),
        "gender": choice("gender", "Gender", GENDERS),
        "degree_level": choice("degree_level", "Degree level", DEGREE_LEVELS, True),
        "date_of_birth": date_value("date_of_birth", "Date of birth", True),
        "gpa": number("gpa", "GPA", 0, 4),
        "institution_attended": text("institution_attended", "Institution", maxlen=200),
        "country": text("country", "Country", True, 100),
        "subject_id": number("subject_id", "Subject", 1, 4294967295, whole=True),
    }
    if data["date_of_birth"] >= date.today():
        raise FormError("Date of birth must be in the past.")
    if data["subject_id"] and not query_one("SELECT 1 FROM subject WHERE subject_id=%s", (data["subject_id"],)):
        raise FormError("Choose a subject from the list.")
    return data


def save_undergrad(student_id):
    execute("""INSERT INTO undergrad_student (student_id, high_school_name, high_school_gpa, intended_major)
               VALUES (%s, %s, %s, %s)""",
            (student_id, text("high_school_name", "High school", maxlen=200),
             number("high_school_gpa", "High school GPA", 0, 5),
             text("intended_major", "Intended major", maxlen=150)))


def save_masters(student_id):
    execute("""INSERT INTO masters_student (student_id, bachelor_degree, bachelor_institution, bachelor_gpa, thesis_interest)
               VALUES (%s, %s, %s, %s, %s)""",
            (student_id, text("bachelor_degree", "Bachelor degree", maxlen=150),
             text("bachelor_institution", "Bachelor institution", maxlen=200),
             number("bachelor_gpa", "Bachelor GPA", 0, 4),
             text("thesis_interest", "Thesis interest")))


def save_phd(student_id):
    execute("""INSERT INTO phd_student (student_id, masters_degree, research_area, publication_count, supervisor_preference)
               VALUES (%s, %s, %s, %s, %s)""",
            (student_id, text("masters_degree", "Masters degree", maxlen=150),
             text("research_area", "Research area", maxlen=200),
             number("publication_count", "Publication count", 0, 1000, whole=True) or 0,
             text("supervisor_preference", "Supervisor preference", maxlen=150)))


def save_level_details(student_id, level):
    execute("DELETE FROM undergrad_student WHERE student_id=%s", (student_id,))
    execute("DELETE FROM masters_student WHERE student_id=%s", (student_id,))
    execute("DELETE FROM phd_student WHERE student_id=%s", (student_id,))
    if level == "Undergraduate":
        save_undergrad(student_id)
    elif level == "Masters":
        save_masters(student_id)
    else:
        save_phd(student_id)


def form_lists():
    return {"subjects": query("SELECT * FROM subject ORDER BY name"),
            "levels": DEGREE_LEVELS, "genders": GENDERS}


def read_signup_account():
    email = text("email", "Email", True).lower()
    if "@" not in email:
        raise FormError("Enter a valid email address.")
    username = text("username", "Username", True, 30)
    if not re.fullmatch(r"[A-Za-z0-9._-]{3,30}", username):
        raise FormError("Username must be 3 to 30 characters: letters, digits, dot, dash or underscore.")
    password = request.form.get("password", "")
    if len(password) < 8:
        raise FormError("Password must be at least 8 characters.")
    if password != request.form.get("password2", ""):
        raise FormError("The two passwords do not match.")
    if query_one("SELECT 1 FROM student WHERE email=%s", (email,)):
        raise FormError("That email already has an account. Log in instead.")
    if query_one("SELECT 1 FROM student WHERE username=%s", (username,)):
        raise FormError("That username is taken. Choose another one.")
    return email, username, password


def create_student(email, username, password, data):
    password_hash = generate_password_hash(password, "pbkdf2:sha256")
    with transaction():
        student_id = execute("""INSERT INTO student (username, email, password_hash, first_name, last_name, gender,
                                                     degree_level, date_of_birth, gpa, institution_attended, country, subject_id)
                                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                             (username, email, password_hash, data["first_name"], data["last_name"], data["gender"],
                              data["degree_level"], data["date_of_birth"], data["gpa"], data["institution_attended"],
                              data["country"], data["subject_id"]))
        save_level_details(student_id, data["degree_level"])
    return student_id


@bp.route("/register", methods=["GET", "POST"])
def register():
    error = None
    if request.method == "POST":
        try:
            email, username, password = read_signup_account()
            student_id = create_student(email, username, password, read_profile())
            session.clear()
            session["student_id"] = student_id
            flash("Account created. Add your language scores so eligibility checks are accurate.", "success")
            return redirect(url_for("student.profile"))
        except FormError as exc:
            error = str(exc)
        except (pymysql.err.IntegrityError, pymysql.err.DataError) as exc:
            current_app.logger.error("Signup rejected: %s", exc)
            error = explain_db_error(exc)
    return render_template("register.html", error=error, v=request.form, **form_lists())


def page_after_login():
    page = request.args.get("next", "")
    if not page.startswith("/") or page.startswith("//") or "\\" in page:
        return url_for("student.dashboard")
    return page


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        who = request.form.get("username", "").strip()
        row = query_one("SELECT student_id, password_hash FROM student WHERE username=%s OR email=%s",
                        (who, who.lower()))
        if row and check_password_hash(row["password_hash"], request.form.get("password", "")):
            session.clear()
            session["student_id"] = row["student_id"]
            return redirect(page_after_login())
        flash("Username or password is incorrect.", "error")
    return render_template("login.html")


@bp.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("public.home"))


def due_reminders(student_id):
    return query("""
        SELECT a.*, s.title, s.deadline FROM v_application a JOIN scholarship s USING (scholarship_id)
         WHERE a.student_id=%s AND a.status IN ('Draft','Submitted','Under Review')
           AND ((a.reminder_date IS NOT NULL AND a.reminder_date <= CURDATE())
                OR (a.status='Draft' AND a.days_to_deadline BETWEEN 0 AND 14))
         ORDER BY s.deadline""", (student_id,))


@bp.get("/dashboard")
@login_required
def dashboard():
    sid = g.student["student_id"]
    counts = query_one("""SELECT
        (SELECT COUNT(*) FROM application WHERE student_id=%s) AS applications,
        (SELECT COUNT(*) FROM saves WHERE student_id=%s) AS saved,
        (SELECT COUNT(*) FROM eligibility_check WHERE student_id=%s) AS checks""", (sid, sid, sid))
    return render_template(
        "dashboard.html", reminders=due_reminders(sid), counts=counts,
        applications=query("""SELECT a.*, s.title, s.deadline FROM v_application a
                                JOIN scholarship s USING (scholarship_id)
                               WHERE a.student_id=%s ORDER BY a.application_id DESC LIMIT 5""", (sid,)),
        events=query("""SELECT e.*, r.attendance_status FROM registers_for r JOIN event e USING (event_id)
                         WHERE r.student_id=%s AND r.attendance_status<>'Cancelled'
                         ORDER BY e.start_datetime DESC LIMIT 5""", (sid,)))


def update_student(student_id, data):
    execute("""UPDATE student SET first_name=%s, last_name=%s, gender=%s, degree_level=%s, date_of_birth=%s,
                      gpa=%s, institution_attended=%s, country=%s, subject_id=%s
                WHERE student_id=%s""",
            (data["first_name"], data["last_name"], data["gender"], data["degree_level"], data["date_of_birth"],
             data["gpa"], data["institution_attended"], data["country"], data["subject_id"], student_id))


def profile_values(student_id):
    values = dict(g.student)
    values.update(query_one("SELECT * FROM undergrad_student WHERE student_id=%s", (student_id,)) or {})
    values.update(query_one("SELECT * FROM masters_student WHERE student_id=%s", (student_id,)) or {})
    values.update(query_one("SELECT * FROM phd_student WHERE student_id=%s", (student_id,)) or {})
    return {key: "" if value is None else value for key, value in values.items()}


@bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    sid = g.student["student_id"]
    if request.method == "POST":
        data = read_profile()
        with transaction():
            update_student(sid, data)
            save_level_details(sid, data["degree_level"])
        flash("Profile saved.", "success")
        return redirect(url_for("student.profile"))
    return render_template(
        "profile.html", v=profile_values(sid), test_types=TEST_TYPES,
        languages=query("SELECT * FROM student_language WHERE student_id=%s ORDER BY language, test_type", (sid,)),
        **form_lists())


@bp.post("/profile/language")
@login_required
def add_language():
    execute("""INSERT INTO student_language (student_id, language, test_type, score)
               VALUES (%s,%s,%s,%s) ON DUPLICATE KEY UPDATE score=VALUES(score)""",
            (g.student["student_id"], text("language", "Language", True, 50),
             choice("test_type", "Test", TEST_TYPES, True),
             number("score", "Score", 0, 999, True)))
    flash("Language score saved.", "success")
    return redirect(url_for("student.profile"))


@bp.post("/profile/language/delete")
@login_required
def delete_language():
    execute("DELETE FROM student_language WHERE student_id=%s AND language=%s AND test_type=%s",
            (g.student["student_id"], request.form.get("language"), request.form.get("test_type")))
    flash("Language score removed.", "success")
    return redirect(url_for("student.profile"))


# ---------- eligibility ----------
@bp.post("/scholarships/<int:sid>/check")
@login_required
def check(sid):
    or_404(query_one("SELECT 1 FROM scholarship WHERE scholarship_id=%s", (sid,)))
    return redirect(url_for("student.check_result", cid=run_check(g.student["student_id"], sid)))


@bp.get("/checks/<int:cid>")
@login_required
def check_result(cid):
    c = or_404(query_one("""SELECT c.*, s.title, s.deadline FROM eligibility_check c
                              JOIN scholarship s USING (scholarship_id)
                             WHERE c.check_id=%s AND c.student_id=%s""", (cid, g.student["student_id"])))
    other = query_one("SELECT other_requirements FROM eligibility_criteria WHERE scholarship_id=%s",
                      (c["scholarship_id"],))
    return render_template(
        "check_result.html", c=c, other=other and other["other_requirements"],
        rows=evaluate(g.student["student_id"], c["scholarship_id"]))


@bp.get("/checks")
@login_required
def checks():
    rows = query("""SELECT c.*, s.title,
                      (SELECT GROUP_CONCAT(failed_criterion SEPARATOR ', ')
                         FROM eligibility_check_failed_criteria f WHERE f.check_id=c.check_id) AS failed
                      FROM eligibility_check c JOIN scholarship s USING (scholarship_id)
                     WHERE c.student_id=%s ORDER BY c.check_id DESC""", (g.student["student_id"],))
    return render_template("checks.html", rows=rows)


# ---------- wishlist ----------
@bp.get("/wishlist")
@login_required
def wishlist():
    rows = query("""SELECT sv.note, sv.added_on, s.*, u.name AS university_name
                      FROM saves sv JOIN v_scholarship s USING (scholarship_id)
                      JOIN university u USING (university_id)
                     WHERE sv.student_id=%s ORDER BY s.is_open DESC, s.deadline""",
                 (g.student["student_id"],))
    return render_template("wishlist.html", rows=rows)


@bp.post("/scholarships/<int:sid>/save")
@login_required
def save(sid):
    or_404(query_one("SELECT 1 FROM scholarship WHERE scholarship_id=%s", (sid,)))
    execute("""INSERT INTO saves (student_id, scholarship_id, note) VALUES (%s,%s,%s)
               ON DUPLICATE KEY UPDATE note=VALUES(note)""",
            (g.student["student_id"], sid, text("note", "Note", maxlen=500)))
    flash("Saved to your wishlist.", "success")
    return back("student.wishlist")


@bp.post("/scholarships/<int:sid>/unsave")
@login_required
def unsave(sid):
    execute("DELETE FROM saves WHERE student_id=%s AND scholarship_id=%s", (g.student["student_id"], sid))
    flash("Removed from your wishlist.", "success")
    return back("student.wishlist")


# ---------- reviews ----------
@bp.post("/scholarships/<int:sid>/review")
@login_required
def review(sid):
    or_404(query_one("SELECT 1 FROM scholarship WHERE scholarship_id=%s", (sid,)))
    execute("""INSERT INTO review (student_id, scholarship_id, rating, title, comment)
               VALUES (%s,%s,%s,%s,%s)
               ON DUPLICATE KEY UPDATE rating=VALUES(rating), title=VALUES(title), comment=VALUES(comment)""",
            (g.student["student_id"], sid, number("rating", "Rating", 1, 5, True, whole=True),
             text("title", "Title", maxlen=150), text("comment", "Comment", maxlen=3000)))
    flash("Review saved.", "success")
    return redirect(url_for("public.scholarship", sid=sid) + "#reviews")


@bp.post("/scholarships/<int:sid>/review/delete")
@login_required
def delete_review(sid):
    execute("DELETE FROM review WHERE student_id=%s AND scholarship_id=%s", (g.student["student_id"], sid))
    flash("Review deleted.", "success")
    return redirect(url_for("public.scholarship", sid=sid) + "#reviews")
