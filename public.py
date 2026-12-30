"""Search and browse, universities, events and news."""
from datetime import date, datetime

from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from db import execute, query, query_one, transaction
from helpers import EVENT_TYPES, FUNDING_TYPES, or_404
from security import login_required

bp = Blueprint("public", __name__)

SCHOLARSHIP_LIST = """
    SELECT s.*, u.name AS university_name, u.city,
           (SELECT GROUP_CONCAT(sub.name ORDER BY sub.name SEPARATOR ', ')
              FROM covers c JOIN subject sub USING (subject_id)
             WHERE c.scholarship_id = s.scholarship_id) AS subjects
      FROM v_scholarship s
      JOIN university u USING (university_id)
"""

SEARCH_SCHOLARSHIPS = SCHOLARSHIP_LIST + """
     WHERE (%(q)s = '' OR s.title LIKE %(like)s OR s.description LIKE %(like)s OR u.name LIKE %(like)s)
       AND (%(funding)s = '' OR s.funding_type = %(funding)s)
       AND (%(subject)s = 0 OR EXISTS (SELECT 1 FROM covers c
                                        WHERE c.scholarship_id = s.scholarship_id AND c.subject_id = %(subject)s))
       AND (%(field)s = '' OR EXISTS (SELECT 1 FROM covers c JOIN subject sb USING (subject_id)
                                       WHERE c.scholarship_id = s.scholarship_id AND sb.field_category = %(field)s))
       AND (%(university)s = 0 OR s.university_id = %(university)s)
       AND (%(before)s IS NULL OR s.deadline <= %(before)s)
       AND (%(status)s = 'all' OR (%(status)s = 'open' AND s.is_open = 1) OR (%(status)s = 'closed' AND s.is_open = 0))
"""

SORT_ORDERS = {
    "deadline": "s.is_open DESC, s.deadline",
    "newest": "s.posted_on DESC",
    "rating": "s.avg_rating DESC, s.deadline",
    "popular": "s.wishlist_count DESC, s.deadline",
}

UNIVERSITY_LIST = """
    SELECT u.*,
           (SELECT COUNT(*) FROM v_scholarship s
             WHERE s.university_id=u.university_id AND s.is_open=1) AS open_count,
           (SELECT ROUND(AVG(r.rating),2) FROM review r JOIN scholarship s USING (scholarship_id)
             WHERE s.university_id=u.university_id) AS avg_rating,
           (SELECT COUNT(*) FROM review r JOIN scholarship s USING (scholarship_id)
             WHERE s.university_id=u.university_id) AS review_count
      FROM university u
"""

NEWS_LIST = """
    SELECT n.*, a.author, a.source, al.alumni_name, al.graduation_year, al.achievement_title,
           s.title AS scholarship_title
      FROM news_item n
      LEFT JOIN news_article a USING (news_id)
      LEFT JOIN alumni_achievement al USING (news_id)
      LEFT JOIN scholarship s ON s.scholarship_id = n.scholarship_id
"""


@bp.get("/")
def home():
    closing = query(SCHOLARSHIP_LIST + " WHERE s.is_open = 1 ORDER BY s.deadline LIMIT 5")
    events = query("""SELECT e.*, u.name AS university_name FROM v_event e
                        JOIN university u USING (university_id)
                       WHERE e.start_datetime >= NOW() ORDER BY e.start_datetime LIMIT 3""")
    news = query("SELECT * FROM news_item ORDER BY published_on DESC LIMIT 3")
    stats = query_one("""SELECT (SELECT COUNT(*) FROM v_scholarship WHERE is_open=1) AS open_count,
                                (SELECT COUNT(*) FROM university) AS universities,
                                (SELECT COUNT(*) FROM student) AS students""")
    fields = query("""SELECT sub.field_category, COUNT(DISTINCT s.scholarship_id) AS n
                        FROM subject sub JOIN covers c ON c.subject_id = sub.subject_id
                        JOIN v_scholarship s ON s.scholarship_id = c.scholarship_id
                       WHERE s.is_open = 1 GROUP BY sub.field_category ORDER BY n DESC""")
    return render_template("home.html", closing=closing, events=events, news=news, stats=stats, fields=fields)


def read_search_filters():
    args = request.args
    q = args.get("q", "").strip()
    funding = args.get("funding", "")
    try:
        before = date.fromisoformat(args.get("before", ""))
    except ValueError:
        before = None
    return {
        "q": q, "like": f"%{q}%",
        "funding": funding if funding in FUNDING_TYPES else "",
        "subject": int(args["subject"]) if args.get("subject", "").isdigit() else 0,
        "field": args.get("field", ""),
        "university": int(args["university"]) if args.get("university", "").isdigit() else 0,
        "before": before,
        "status": args.get("status", "open") if args.get("status") in ("open", "closed", "all") else "open",
    }


@bp.get("/scholarships")
def scholarships():
    filters = read_search_filters()
    sort = request.args.get("sort") if request.args.get("sort") in SORT_ORDERS else "deadline"
    rows = query(SEARCH_SCHOLARSHIPS + " ORDER BY " + SORT_ORDERS[sort], filters)
    return render_template(
        "scholarships.html", rows=rows, status=filters["status"], sort=sort, funding_types=FUNDING_TYPES,
        subjects=query("SELECT * FROM subject ORDER BY name"),
        fields=[r["field_category"] for r in query("SELECT DISTINCT field_category FROM subject ORDER BY 1")],
        universities=query("SELECT university_id, name FROM university ORDER BY name"))


def funding_details(s):
    if s["funding_type"] == "Fully Funded":
        return query_one("SELECT * FROM fully_funded WHERE scholarship_id=%s", (s["scholarship_id"],))
    return query_one("SELECT * FROM partially_funded WHERE scholarship_id=%s", (s["scholarship_id"],))


def my_activity(sid):
    mine = {"saved": None, "application": None, "review": None}
    if g.student:
        key = (g.student["student_id"], sid)
        mine["saved"] = query_one("SELECT * FROM saves WHERE student_id=%s AND scholarship_id=%s", key)
        mine["application"] = query_one("SELECT * FROM application WHERE student_id=%s AND scholarship_id=%s", key)
        mine["review"] = query_one("SELECT * FROM review WHERE student_id=%s AND scholarship_id=%s", key)
    return mine


@bp.get("/scholarships/<int:sid>")
def scholarship(sid):
    s = or_404(query_one(SCHOLARSHIP_LIST + " WHERE s.scholarship_id=%s", (sid,)))
    criteria = query_one("SELECT * FROM eligibility_criteria WHERE scholarship_id=%s", (sid,))
    criteria_id = criteria["criteria_id"] if criteria else None
    return render_template(
        "scholarship.html", s=s, funding=funding_details(s), criteria=criteria, mine=my_activity(sid),
        levels=query("SELECT degree_level FROM criteria_degree_level WHERE criteria_id=%s", (criteria_id,)),
        tests=query("SELECT * FROM criteria_language_req WHERE criteria_id=%s", (criteria_id,)),
        university=query_one("SELECT * FROM university WHERE university_id=%s", (s["university_id"],)),
        documents=query("SELECT required_document FROM scholarship_required_doc WHERE scholarship_id=%s", (sid,)),
        reviews=query("""SELECT r.*, st.first_name, st.last_name FROM review r
                           JOIN student st USING (student_id)
                          WHERE r.scholarship_id=%s ORDER BY r.posted_on DESC""", (sid,)),
        events=query("""SELECT e.* FROM event_scholarship es JOIN event e USING (event_id)
                         WHERE es.scholarship_id=%s ORDER BY e.start_datetime""", (sid,)),
        news=query("SELECT * FROM news_item WHERE scholarship_id=%s ORDER BY published_on DESC", (sid,)))


@bp.get("/universities")
def universities():
    rows = query(UNIVERSITY_LIST + " ORDER BY u.world_ranking IS NULL, u.world_ranking, u.name")
    return render_template("universities.html", rows=rows)


@bp.get("/universities/<int:uid>")
def university(uid):
    u = or_404(query_one(UNIVERSITY_LIST + " WHERE u.university_id=%s", (uid,)))
    return render_template(
        "university.html", u=u,
        emails=query("SELECT contact_email FROM university_contact_email WHERE university_id=%s", (uid,)),
        rows=query(SCHOLARSHIP_LIST + " WHERE s.university_id=%s ORDER BY s.is_open DESC, s.deadline", (uid,)),
        reviews=query("""SELECT r.*, st.first_name, st.last_name, s.title AS scholarship_title
                           FROM review r JOIN student st USING (student_id)
                           JOIN scholarship s USING (scholarship_id)
                          WHERE s.university_id=%s ORDER BY r.posted_on DESC LIMIT 10""", (uid,)))


@bp.get("/events")
def events():
    kind = request.args.get("type", "")
    when = "past" if request.args.get("when") == "past" else "upcoming"
    rows = query("""SELECT e.*, u.name AS university_name FROM v_event e
                      JOIN university u USING (university_id)
                     WHERE (%(kind)s = '' OR e.event_type = %(kind)s)
                       AND ((%(when)s = 'upcoming' AND e.end_datetime >= NOW())
                         OR (%(when)s = 'past' AND e.end_datetime < NOW()))
                     ORDER BY e.start_datetime""",
                 {"kind": kind if kind in EVENT_TYPES else "", "when": when})
    if when == "past":
        rows.reverse()
    return render_template("events.html", rows=rows, types=EVENT_TYPES, kind=request.args.get("type"), when=when)


def event_extra_details(e):
    if e["event_type"] == "Scholarship Fair":
        return query_one("SELECT * FROM scholarship_fair WHERE event_id=%s", (e["event_id"],))
    if e["event_type"] == "Webinar":
        return query_one("SELECT * FROM webinar WHERE event_id=%s", (e["event_id"],))
    return query_one("SELECT * FROM seminar WHERE event_id=%s", (e["event_id"],))


@bp.get("/events/<int:eid>")
def event(eid):
    e = or_404(query_one("""SELECT e.*, u.name AS university_name FROM v_event e
                              JOIN university u USING (university_id) WHERE e.event_id=%s""", (eid,)))
    registration = None
    if g.student:
        registration = query_one("SELECT * FROM registers_for WHERE student_id=%s AND event_id=%s",
                                 (g.student["student_id"], eid))
    return render_template(
        "event.html", e=e, extra=event_extra_details(e), registration=registration,
        started=e["start_datetime"] <= datetime.now(),
        promoted=query("""SELECT s.scholarship_id, s.title FROM event_scholarship es
                            JOIN scholarship s USING (scholarship_id) WHERE es.event_id=%s""", (eid,)))


def registration_problem(e, seats_taken, my_registration):
    if e["start_datetime"] <= datetime.now():
        return "Registration is closed because this event has started."
    if my_registration and my_registration["attendance_status"] != "Cancelled":
        return "You are already registered."
    if e["capacity"] is not None and seats_taken >= e["capacity"]:
        return "This event is full."
    return None


@bp.post("/events/<int:eid>/register")
@login_required
def register_event(eid):
    student_id = g.student["student_id"]
    with transaction():
        e = or_404(query_one("SELECT * FROM event WHERE event_id=%s FOR UPDATE", (eid,)))
        seats_taken = query_one("""SELECT COUNT(*) AS n FROM registers_for
                                    WHERE event_id=%s AND attendance_status<>'Cancelled' FOR UPDATE""", (eid,))["n"]
        mine = query_one("SELECT * FROM registers_for WHERE student_id=%s AND event_id=%s", (student_id, eid))
        problem = registration_problem(e, seats_taken, mine)
        if problem:
            flash(problem, "error")
        else:
            execute("""INSERT INTO registers_for (student_id, event_id) VALUES (%s,%s)
                       ON DUPLICATE KEY UPDATE attendance_status='Registered', registered_at=NOW()""",
                    (student_id, eid))
            flash("You are registered.", "success")
    return redirect(url_for("public.event", eid=eid))


@bp.post("/events/<int:eid>/cancel")
@login_required
def cancel_event(eid):
    execute("""UPDATE registers_for r JOIN event e USING (event_id)
                  SET r.attendance_status='Cancelled'
                WHERE r.student_id=%s AND r.event_id=%s AND e.start_datetime > NOW()""",
            (g.student["student_id"], eid))
    flash("Registration cancelled.", "success")
    return redirect(url_for("public.event", eid=eid))


@bp.get("/news")
def news():
    kind = request.args.get("type", "")
    if kind not in ("articles", "alumni"):
        kind = ""
    rows = query(NEWS_LIST + """
                 WHERE (%(kind)s = ''
                    OR (%(kind)s = 'articles' AND a.news_id IS NOT NULL)
                    OR (%(kind)s = 'alumni' AND al.news_id IS NOT NULL))
                 ORDER BY n.published_on DESC""", {"kind": kind})
    return render_template("news.html", kind=request.args.get("type"), rows=rows)


@bp.get("/news/<int:nid>")
def news_item(nid):
    return render_template("news_item.html", n=or_404(query_one(NEWS_LIST + " WHERE n.news_id=%s", (nid,))))
