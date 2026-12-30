"""Applications, document upload and tracking."""
import os
import uuid

from flask import (Blueprint, abort, current_app, flash, g, redirect, render_template, request,
                   send_from_directory, session, url_for)

import config
from db import execute, query, query_one, transaction
from helpers import date_value, or_404, text
from security import login_required

bp = Blueprint("applications", __name__)


def log_status(application_id, status, note=None):
    execute("""UPDATE application SET status=%s,
                 submitted_on = IF(%s='Submitted', NOW(), submitted_on)
               WHERE application_id=%s""", (status, status, application_id))
    execute("""INSERT INTO application_status_log (application_id, log_no, status, note)
               SELECT %s, COALESCE(MAX(log_no),0)+1, %s, %s
                 FROM application_status_log WHERE application_id=%s""",
            (application_id, status, note, application_id))


def my_application(aid):
    return or_404(query_one("SELECT * FROM application WHERE application_id=%s AND student_id=%s",
                            (aid, g.student["student_id"])))


def my_application_locked(aid):
    return or_404(query_one("SELECT * FROM application WHERE application_id=%s AND student_id=%s FOR UPDATE",
                            (aid, g.student["student_id"])))


def missing_documents(application):
    return [r["required_document"] for r in query(
        """SELECT required_document FROM scholarship_required_doc r
            WHERE r.scholarship_id=%s AND NOT EXISTS (
                  SELECT 1 FROM application_document d
                   WHERE d.application_id=%s AND d.doc_type=r.required_document
                     AND d.verification_status<>'Rejected')""",
        (application["scholarship_id"], application["application_id"]))]


def is_open(scholarship_id):
    row = query_one("SELECT is_open FROM v_scholarship WHERE scholarship_id=%s", (scholarship_id,))
    return bool(or_404(row)["is_open"])


def to_detail(aid):
    return redirect(url_for("applications.detail", aid=aid))


@bp.get("/applications")
@login_required
def index():
    rows = query("""SELECT a.*, s.title, s.deadline, u.name AS university_name
                      FROM v_application a JOIN scholarship s USING (scholarship_id)
                      JOIN university u USING (university_id)
                     WHERE a.student_id=%s ORDER BY s.deadline""", (g.student["student_id"],))
    return render_template("applications.html", rows=rows)


@bp.post("/scholarships/<int:sid>/apply")
@login_required
def apply(sid):
    me = g.student["student_id"]
    existing = query_one("SELECT application_id FROM application WHERE student_id=%s AND scholarship_id=%s",
                         (me, sid))
    if existing:
        return to_detail(existing["application_id"])
    if not is_open(sid):
        flash("The deadline for this scholarship has passed.", "error")
        return redirect(url_for("public.scholarship", sid=sid))
    with transaction():
        aid = execute("INSERT INTO application (student_id, scholarship_id) VALUES (%s,%s)", (me, sid))
        log_status(aid, "Draft", "Application started")
    flash("Draft created. Upload the documents, then submit.", "success")
    return to_detail(aid)


@bp.get("/applications/<int:aid>")
@login_required
def detail(aid):
    my_application(aid)
    a = query_one("""SELECT a.*, s.title, s.deadline, s.application_url, u.name AS university_name
                       FROM v_application a JOIN scholarship s USING (scholarship_id)
                       JOIN university u USING (university_id) WHERE a.application_id=%s""", (aid,))
    required = [r["required_document"] for r in query(
        "SELECT required_document FROM scholarship_required_doc WHERE scholarship_id=%s", (a["scholarship_id"],))]
    return render_template(
        "application.html", a=a, required=required, missing=missing_documents(a),
        documents=query("SELECT * FROM application_document WHERE application_id=%s ORDER BY doc_no", (aid,)),
        history=query("SELECT * FROM application_status_log WHERE application_id=%s ORDER BY log_no DESC", (aid,)))


def file_extension(file):
    if file and "." in file.filename:
        return file.filename.rsplit(".", 1)[-1].lower()
    return ""


def upload_problem(application, file):
    if application["status"] not in ("Draft", "Submitted", "Under Review"):
        return "Documents cannot be added to this application any more."
    if not file or not file.filename:
        return "Choose a file to upload."
    if file_extension(file) not in config.ALLOWED_EXTENSIONS:
        return "Upload a PDF, Word document or image."
    return None


def store_document(aid, doc_type, file):
    stored_name = f"{uuid.uuid4().hex}.{file_extension(file)}"
    path = os.path.join(current_app.config["UPLOAD_DIR"], stored_name)
    os.makedirs(current_app.config["UPLOAD_DIR"], exist_ok=True)
    file.save(path)
    try:
        with transaction():
            my_application_locked(aid)
            execute("""INSERT INTO application_document (application_id, doc_no, doc_type, file_name, file_path)
                       SELECT %s, COALESCE(MAX(doc_no),0)+1, %s, %s, %s
                         FROM application_document WHERE application_id=%s""",
                    (aid, doc_type, os.path.basename(file.filename)[-255:], stored_name, aid))
    except Exception:
        os.remove(path)
        raise


@bp.post("/applications/<int:aid>/documents")
@login_required
def upload(aid):
    file = request.files.get("file")
    doc_type = text("doc_type", "Document type", True, 100)
    problem = upload_problem(my_application(aid), file)
    if problem:
        flash(problem, "error")
        return to_detail(aid)
    store_document(aid, doc_type, file)
    flash("Document uploaded.", "success")
    return to_detail(aid)


@bp.post("/applications/<int:aid>/documents/<int:doc_no>/delete")
@login_required
def delete_document(aid, doc_no):
    if my_application(aid)["status"] != "Draft":
        flash("Documents can only be removed while the application is a draft.", "error")
        return to_detail(aid)
    key = (aid, doc_no)
    doc = or_404(query_one("SELECT file_path FROM application_document WHERE application_id=%s AND doc_no=%s", key))
    execute("DELETE FROM application_document WHERE application_id=%s AND doc_no=%s", key)
    path = os.path.join(current_app.config["UPLOAD_DIR"], os.path.basename(doc["file_path"]))
    if os.path.exists(path) and not os.path.basename(path).startswith("sample"):
        os.remove(path)
    flash("Document removed.", "success")
    return to_detail(aid)


@bp.get("/documents/<int:aid>/<int:doc_no>")
def download(aid, doc_no):
    """Only the owner or staff may open a document."""
    if not session.get("is_staff"):
        if g.student is None:
            abort(403)
        my_application(aid)
    doc = or_404(query_one("SELECT * FROM application_document WHERE application_id=%s AND doc_no=%s",
                           (aid, doc_no)))
    return send_from_directory(current_app.config["UPLOAD_DIR"], doc["file_path"],
                               as_attachment=True, download_name=doc["file_name"])


@bp.post("/applications/<int:aid>/notes")
@login_required
def notes(aid):
    my_application(aid)
    execute("UPDATE application SET progress_note=%s, reminder_date=%s WHERE application_id=%s",
            (text("progress_note", "Progress note", maxlen=500),
             date_value("reminder_date", "Reminder date"), aid))
    flash("Notes saved.", "success")
    return to_detail(aid)


def submit_application(a):
    missing = missing_documents(a)
    if a["status"] != "Draft":
        flash("Only a draft can be submitted.", "error")
    elif not is_open(a["scholarship_id"]):
        flash("The deadline has passed, so this can no longer be submitted.", "error")
    elif missing:
        flash("Upload these first: " + ", ".join(missing), "error")
    else:
        log_status(a["application_id"], "Submitted", "Submitted by student")
        flash("Application submitted.", "success")


def withdraw_application(a):
    if a["status"] in ("Draft", "Submitted", "Under Review"):
        log_status(a["application_id"], "Withdrawn", "Withdrawn by student")
        flash("Application withdrawn.", "success")
    else:
        flash("That action is not available for this application.", "error")


def reopen_application(a):
    if a["status"] == "Withdrawn" and is_open(a["scholarship_id"]):
        log_status(a["application_id"], "Draft", "Reopened by student")
        flash("Application reopened as a draft.", "success")
    else:
        flash("That action is not available for this application.", "error")


@bp.post("/applications/<int:aid>/<any(submit, withdraw, reopen):action>")
@login_required
def change(aid, action):
    actions = {"submit": submit_application, "withdraw": withdraw_application, "reopen": reopen_application}
    with transaction():
        actions[action](my_application_locked(aid))
    return to_detail(aid)
