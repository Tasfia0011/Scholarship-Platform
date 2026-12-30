"""Admin panel: review applications and manage the data students see."""
import pymysql
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from db import execute, query, query_one, transaction
from helpers import (DEGREE_LEVELS, EVENT_TYPES, FUNDING_TYPES, GENDERS, TEST_TYPES, FormError,
                     choice, date_value, number, or_404, text, web_link)
from routes.applications import log_status
from security import staff_required

bp = Blueprint("staff", __name__, url_prefix="/staff")

NEXT_STATUS = {"Submitted": ["Under Review", "Accepted", "Rejected"],
               "Under Review": ["Accepted", "Rejected"],
               "Accepted": ["Under Review"], "Rejected": ["Under Review"]}
BIG = 4294967295


def blank_if_none(values):
    return {key: "" if value is None else value for key, value in values.items()}


def try_delete(sql, value, blocked_message):
    try:
        execute(sql, (value,))
        flash("Deleted.", "success")
    except pymysql.err.IntegrityError:
        flash(blocked_message, "error")


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        admin = query_one("SELECT admin_id, password_hash FROM admin WHERE username=%s",
                          (request.form.get("username", "").strip(),))
        if admin and check_password_hash(admin["password_hash"], request.form.get("password", "")):
            session.clear()
            session["is_staff"] = True
            session["admin_id"] = admin["admin_id"]
            return redirect(url_for("staff.applications"))
        flash("Username or password is incorrect.", "error")
    return render_template("staff/login.html")


# ---------- applications ----------
@bp.get("/")
@staff_required
def applications():
    status = request.args.get("status", "")
    if status not in (*NEXT_STATUS, "Withdrawn"):
        status = ""
    rows = query("""SELECT a.*, s.title, st.first_name, st.last_name,
                           (SELECT COUNT(*) FROM application_document d
                             WHERE d.application_id=a.application_id AND d.verification_status='Pending') AS pending
                      FROM application a JOIN scholarship s USING (scholarship_id)
                      JOIN student st USING (student_id)
                     WHERE (%(status)s = '' AND a.status <> 'Draft')
                        OR (%(status)s <> '' AND a.status = %(status)s)
                     ORDER BY a.submitted_on DESC""", {"status": status})
    return render_template("staff/applications.html", rows=rows, status=status)


@bp.get("/applications/<int:aid>")
@staff_required
def application(aid):
    a = or_404(query_one("""SELECT a.*, s.title, st.first_name, st.last_name, st.email, st.gpa,
                                   st.degree_level, st.country
                              FROM application a JOIN scholarship s USING (scholarship_id)
                              JOIN student st USING (student_id) WHERE a.application_id=%s""", (aid,)))
    return render_template(
        "staff/application.html", a=a, options=NEXT_STATUS.get(a["status"], []),
        documents=query("SELECT * FROM application_document WHERE application_id=%s ORDER BY doc_no", (aid,)),
        history=query("SELECT * FROM application_status_log WHERE application_id=%s ORDER BY log_no DESC", (aid,)))


@bp.post("/applications/<int:aid>/status")
@staff_required
def set_status(aid):
    with transaction():
        a = or_404(query_one("SELECT status FROM application WHERE application_id=%s FOR UPDATE", (aid,)))
        new_status = choice("status", "Status", NEXT_STATUS.get(a["status"], []), True)
        log_status(aid, new_status, text("note", "Note", maxlen=500))
    flash(f"Status changed to {new_status}.", "success")
    return redirect(url_for("staff.application", aid=aid))


@bp.post("/applications/<int:aid>/documents/<int:doc_no>")
@staff_required
def verify(aid, doc_no):
    execute("UPDATE application_document SET verification_status=%s WHERE application_id=%s AND doc_no=%s",
            (choice("verification_status", "Status", ["Pending", "Verified", "Rejected"], True), aid, doc_no))
    flash("Document status saved.", "success")
    return redirect(url_for("staff.application", aid=aid))


# ---------- scholarships ----------
@bp.get("/scholarships")
@staff_required
def scholarships():
    return render_template("staff/scholarships.html", rows=query(
        """SELECT s.*, u.name AS university_name,
             (SELECT COUNT(*) FROM application a WHERE a.scholarship_id=s.scholarship_id) AS applications
             FROM v_scholarship s JOIN university u USING (university_id) ORDER BY s.deadline DESC"""))


def read_scholarship_form():
    return {
        "university_id": number("university_id", "University", 1, BIG, True, True),
        "title": text("title", "Title", True, 200),
        "description": text("description", "Description", maxlen=5000),
        "funding_type": choice("funding_type", "Funding type", FUNDING_TYPES, True),
        "funding_amount": number("funding_amount", "Funding amount", 0, 9999999999),
        "currency": (text("currency", "Currency", maxlen=3) or "").upper() or None,
        "deadline": date_value("deadline", "Deadline", True),
        "application_url": web_link("application_url", "Application link"),
    }


def write_scholarship(sid, main):
    values = (main["university_id"], main["title"], main["description"], main["funding_type"],
              main["funding_amount"], main["currency"], main["deadline"], main["application_url"])
    if sid is None:
        return execute("""INSERT INTO scholarship (university_id, title, description, funding_type, funding_amount,
                                                   currency, deadline, application_url)
                          VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""", values)
    execute("""UPDATE scholarship SET university_id=%s, title=%s, description=%s, funding_type=%s,
                      funding_amount=%s, currency=%s, deadline=%s, application_url=%s
                WHERE scholarship_id=%s""", (*values, sid))
    return sid


def save_funding(sid, funding_type):
    execute("DELETE FROM fully_funded WHERE scholarship_id=%s", (sid,))
    execute("DELETE FROM partially_funded WHERE scholarship_id=%s", (sid,))
    if funding_type == "Fully Funded":
        execute("INSERT INTO fully_funded VALUES (%s,%s,%s,%s,%s)",
                (sid, "covers_tuition" in request.form, "covers_housing" in request.form,
                 "covers_travel" in request.form, number("monthly_stipend", "Monthly stipend", 0, 99999999)))
    else:
        execute("INSERT INTO partially_funded VALUES (%s,%s,%s)",
                (sid, number("percentage_covered", "Percentage covered", 0, 100, True),
                 number("maximum_cap_amount", "Maximum cap", 0, 9999999999)))


def save_criteria(sid):
    execute("""INSERT INTO eligibility_criteria (scholarship_id, max_age, gender_requirement, min_gpa, other_requirements)
               VALUES (%s,%s,%s,%s,%s)
               ON DUPLICATE KEY UPDATE max_age=VALUES(max_age), min_gpa=VALUES(min_gpa),
                 gender_requirement=VALUES(gender_requirement), other_requirements=VALUES(other_requirements)""",
            (sid, number("max_age", "Maximum age", 1, 120, whole=True),
             choice("gender_requirement", "Gender", ["Any", *GENDERS], True),
             number("min_gpa", "Minimum GPA", 0, 4), text("other_requirements", maxlen=3000)))
    return query_one("SELECT criteria_id FROM eligibility_criteria WHERE scholarship_id=%s", (sid,))["criteria_id"]


def save_criteria_levels(criteria_id):
    execute("DELETE FROM criteria_degree_level WHERE criteria_id=%s", (criteria_id,))
    for level in set(request.form.getlist("levels")) & set(DEGREE_LEVELS):
        execute("INSERT INTO criteria_degree_level VALUES (%s,%s)", (criteria_id, level))


def save_criteria_tests(criteria_id):
    execute("DELETE FROM criteria_language_req WHERE criteria_id=%s", (criteria_id,))
    for i, test in enumerate(TEST_TYPES):
        score = number(f"test_{i}", f"{test} score", 0, 999)
        if score is not None:
            execute("INSERT INTO criteria_language_req VALUES (%s,%s,%s)", (criteria_id, test, score))


def save_required_documents(sid):
    execute("DELETE FROM scholarship_required_doc WHERE scholarship_id=%s", (sid,))
    names = {}
    for line in request.form.get("documents", "").splitlines():
        if line.strip():
            names.setdefault(line.strip().lower(), line.strip()[:100])
    for name in names.values():
        execute("INSERT INTO scholarship_required_doc VALUES (%s,%s)", (sid, name))


def save_subjects(sid):
    execute("DELETE FROM covers WHERE scholarship_id=%s", (sid,))
    for subject in set(request.form.getlist("subjects")):
        if subject.isdigit():
            execute("INSERT INTO covers VALUES (%s,%s)", (sid, int(subject)))


def save_scholarship(sid):
    main = read_scholarship_form()
    with transaction():
        sid = write_scholarship(sid, main)
        save_funding(sid, main["funding_type"])
        criteria_id = save_criteria(sid)
        save_criteria_levels(criteria_id)
        save_criteria_tests(criteria_id)
        save_required_documents(sid)
        save_subjects(sid)
    return sid


def typed_form_values():
    values = request.form.to_dict()
    return {
        "v": values,
        "levels": request.form.getlist("levels"),
        "chosen": [int(x) for x in request.form.getlist("subjects") if x.isdigit()],
        "scores": {test: values.get(f"test_{i}", "") for i, test in enumerate(TEST_TYPES)},
        "documents": values.get("documents", ""),
    }


def stored_form_values(sid):
    if sid is None:
        return {"v": {}, "levels": [], "chosen": [], "scores": {}, "documents": ""}
    v = or_404(query_one("SELECT * FROM scholarship WHERE scholarship_id=%s", (sid,)))
    v.update(query_one("SELECT * FROM fully_funded WHERE scholarship_id=%s", (sid,)) or {})
    v.update(query_one("SELECT * FROM partially_funded WHERE scholarship_id=%s", (sid,)) or {})
    v.update(query_one("SELECT * FROM eligibility_criteria WHERE scholarship_id=%s", (sid,)) or {})
    criteria_id = v.get("criteria_id")
    return {
        "v": v,
        "levels": [r["degree_level"] for r in query(
            "SELECT degree_level FROM criteria_degree_level WHERE criteria_id=%s", (criteria_id,))],
        "scores": {r["test_type"]: r["min_score"] for r in query(
            "SELECT * FROM criteria_language_req WHERE criteria_id=%s", (criteria_id,))},
        "chosen": [r["subject_id"] for r in query("SELECT subject_id FROM covers WHERE scholarship_id=%s", (sid,))],
        "documents": "\n".join(r["required_document"] for r in query(
            "SELECT required_document FROM scholarship_required_doc WHERE scholarship_id=%s", (sid,))),
    }


@bp.route("/scholarships/new", methods=["GET", "POST"], defaults={"sid": None})
@bp.route("/scholarships/<int:sid>/edit", methods=["GET", "POST"])
@staff_required
def scholarship_form(sid):
    error = None
    if request.method == "POST":
        try:
            saved = save_scholarship(sid)
            flash("Scholarship saved.", "success")
            return redirect(url_for("public.scholarship", sid=saved))
        except FormError as exc:
            error = str(exc)
    form = typed_form_values() if request.method == "POST" else stored_form_values(sid)
    form["v"] = blank_if_none(form["v"])
    return render_template(
        "staff/scholarship_form.html", sid=sid, error=error, **form,
        all_levels=DEGREE_LEVELS, genders=["Any", *GENDERS], funding_types=FUNDING_TYPES, test_types=TEST_TYPES,
        subjects=query("SELECT * FROM subject ORDER BY name"),
        universities=query("SELECT university_id, name FROM university ORDER BY name"))


@bp.post("/scholarships/<int:sid>/delete")
@staff_required
def delete_scholarship(sid):
    try_delete("DELETE FROM scholarship WHERE scholarship_id=%s", sid,
               "This scholarship has applications, so the database will not delete it.")
    return redirect(url_for("staff.scholarships"))


# ---------- universities and subjects ----------
def read_university_form():
    return {"name": text("name", "Name", True, 200), "city": text("city", "City", True, 100),
            "address": text("address", "Address"), "website": web_link("website", "Website"),
            "world_ranking": number("world_ranking", "World ranking", 1, 65535, whole=True),
            "established_year": number("established_year", "Established year", 1901, 2100, whole=True)}


def write_university(uid, data):
    values = (data["name"], data["city"], data["address"], data["website"],
              data["world_ranking"], data["established_year"])
    if uid:
        execute("""UPDATE university SET name=%s, city=%s, address=%s, website=%s,
                          world_ranking=%s, established_year=%s WHERE university_id=%s""", (*values, uid))
        return uid
    return execute("""INSERT INTO university (name, city, address, website, world_ranking, established_year)
                      VALUES (%s, %s, %s, %s, %s, %s)""", values)


def save_university(uid):
    data = read_university_form()
    emails = {e.strip().lower() for e in request.form.get("emails", "").split(",") if e.strip()}
    with transaction():
        uid = write_university(uid, data)
        execute("DELETE FROM university_contact_email WHERE university_id=%s", (uid,))
        for email in emails:
            execute("INSERT INTO university_contact_email VALUES (%s,%s)", (uid, email[:255]))


def stored_university(uid):
    if not uid:
        return {}
    v = or_404(query_one("SELECT * FROM university WHERE university_id=%s", (uid,)))
    v["emails"] = ", ".join(r["contact_email"] for r in query(
        "SELECT contact_email FROM university_contact_email WHERE university_id=%s", (uid,)))
    return v


@bp.route("/universities", methods=["GET", "POST"])
@staff_required
def universities():
    edit = request.args.get("edit", type=int)
    if request.method == "POST":
        save_university(edit)
        flash("University saved.", "success")
        return redirect(url_for("staff.universities"))
    return render_template("staff/universities.html", v=blank_if_none(stored_university(edit)), edit=edit,
                           rows=query("SELECT * FROM university ORDER BY name"),
                           subjects=query("SELECT * FROM subject ORDER BY name"))


@bp.post("/universities/<int:uid>/delete")
@staff_required
def delete_university(uid):
    try_delete("DELETE FROM university WHERE university_id=%s", uid,
               "Remove this university's scholarships and events first.")
    return redirect(url_for("staff.universities"))


@bp.post("/subjects")
@staff_required
def add_subject():
    execute("INSERT INTO subject (name, field_category) VALUES (%s,%s)",
            (text("name", "Subject name", True, 150), text("field_category", "Field", True, 100)))
    flash("Subject added.", "success")
    return redirect(url_for("staff.universities"))


# ---------- events ----------
def save_event_details(eid, kind):
    if kind == "Scholarship Fair":
        execute("INSERT INTO scholarship_fair VALUES (%s,%s,%s)",
                (eid, text("venue", "Venue", True, 200),
                 number("number_of_exhibitors", "Exhibitors", 0, 65535, whole=True)))
    elif kind == "Webinar":
        execute("INSERT INTO webinar (event_id, platform, meeting_link, host_name) VALUES (%s,%s,%s,%s)",
                (eid, text("platform", "Platform", True, 50), web_link("meeting_link", "Meeting link"),
                 text("host_name", "Host", maxlen=150)))
    else:
        execute("INSERT INTO seminar VALUES (%s,%s,%s,%s)",
                (eid, text("speaker", "Speaker", maxlen=150), text("topic", "Topic", maxlen=200),
                 text("host_name", "Host", maxlen=150)))


def create_event():
    kind = choice("event_type", "Event type", EVENT_TYPES, True)
    start = date_value("start_datetime", "Start", True, with_time=True)
    end = date_value("end_datetime", "End", True, with_time=True)
    if end <= start:
        raise FormError("The event must end after it starts.")
    with transaction():
        eid = execute("""INSERT INTO event (university_id, title, description, event_type, capacity,
                                            start_datetime, end_datetime) VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                      (number("university_id", "University", 1, BIG, True, True),
                       text("title", "Title", True, 200), text("description", maxlen=3000), kind,
                       number("capacity", "Seat limit", 1, 100000, whole=True), start, end))
        save_event_details(eid, kind)
        for sid in set(request.form.getlist("scholarships")):
            if sid.isdigit():
                execute("INSERT INTO event_scholarship VALUES (%s,%s)", (eid, int(sid)))


@bp.route("/events", methods=["GET", "POST"])
@staff_required
def events():
    if request.method == "POST":
        create_event()
        flash("Event created.", "success")
        return redirect(url_for("staff.events"))
    return render_template(
        "staff/events.html", types=EVENT_TYPES,
        rows=query("SELECT * FROM v_event ORDER BY start_datetime DESC"),
        universities=query("SELECT university_id, name FROM university ORDER BY name"),
        scholarships=query("SELECT scholarship_id, title FROM scholarship ORDER BY title"))


@bp.get("/events/<int:eid>")
@staff_required
def attendees(eid):
    return render_template(
        "staff/attendees.html", e=or_404(query_one("SELECT * FROM v_event WHERE event_id=%s", (eid,))),
        rows=query("""SELECT r.*, st.first_name, st.last_name, st.email FROM registers_for r
                        JOIN student st USING (student_id) WHERE r.event_id=%s ORDER BY r.registered_at""", (eid,)))


@bp.post("/events/<int:eid>/attendance/<int:student_id>")
@staff_required
def attendance(eid, student_id):
    execute("""UPDATE registers_for SET attendance_status=%s
                WHERE event_id=%s AND student_id=%s AND attendance_status<>'Cancelled'""",
            (choice("attendance_status", "Attendance", ["Registered", "Attended", "No Show"], True),
             eid, student_id))
    flash("Attendance saved.", "success")
    return redirect(url_for("staff.attendees", eid=eid))


@bp.post("/events/<int:eid>/delete")
@staff_required
def delete_event(eid):
    try_delete("DELETE FROM event WHERE event_id=%s", eid, "This event cannot be deleted.")
    return redirect(url_for("staff.events"))


# ---------- news ----------
def create_news():
    kind = choice("kind", "Type", ["article", "alumni"], True)
    with transaction():
        nid = execute("INSERT INTO news_item (scholarship_id, headline, content, category) VALUES (%s,%s,%s,%s)",
                      (number("scholarship_id", "Scholarship", 1, BIG, whole=True),
                       text("headline", "Headline", True), text("content", maxlen=10000),
                       text("category", "Category", maxlen=50)))
        if kind == "article":
            execute("INSERT INTO news_article VALUES (%s,%s,%s)",
                    (nid, text("author", "Author", maxlen=150), text("source", "Source", maxlen=150)))
        else:
            execute("INSERT INTO alumni_achievement VALUES (%s,%s,%s,%s)",
                    (nid, text("alumni_name", "Alumni name", True, 150),
                     number("graduation_year", "Graduation year", 1950, 2100, whole=True),
                     text("achievement_title", "Achievement", True)))


@bp.route("/news", methods=["GET", "POST"])
@staff_required
def news():
    if request.method == "POST":
        create_news()
        flash("News published.", "success")
        return redirect(url_for("staff.news"))
    return render_template("staff/news.html",
                           rows=query("SELECT * FROM news_item ORDER BY published_on DESC"),
                           scholarships=query("SELECT scholarship_id, title FROM scholarship ORDER BY title"))


@bp.post("/news/<int:nid>/delete")
@staff_required
def delete_news(nid):
    try_delete("DELETE FROM news_item WHERE news_id=%s", nid, "This item cannot be deleted.")
    return redirect(url_for("staff.news"))
