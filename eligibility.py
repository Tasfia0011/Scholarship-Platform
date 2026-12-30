"""Eligibility checker: compares a student's profile with a scholarship's rules.

Each rule function returns one row (name, passed, requirement, yours), or None when the scholarship has no such rule.
"""
from db import execute, query, query_one, transaction


def gpa_rule(student, criteria):
    if criteria["min_gpa"] is None:
        return None
    gpa = student["gpa"]
    return ("Minimum GPA", gpa is not None and gpa >= criteria["min_gpa"],
            f"{criteria['min_gpa']} or higher", str(gpa) if gpa is not None else "not in your profile")


def age_rule(student, criteria):
    if criteria["max_age"] is None:
        return None
    return ("Maximum age", student["age"] <= criteria["max_age"],
            f"{criteria['max_age']} or younger", str(student["age"]))


def gender_rule(student, criteria):
    if criteria["gender_requirement"] == "Any":
        return None
    return ("Gender", student["gender"] == criteria["gender_requirement"],
            criteria["gender_requirement"], student["gender"] or "not in your profile")


def degree_rule(student, criteria):
    levels = [r["degree_level"] for r in query(
        "SELECT degree_level FROM criteria_degree_level WHERE criteria_id=%s ORDER BY degree_level",
        (criteria["criteria_id"],))]
    if not levels:
        return None
    return ("Degree level", student["degree_level"] in levels, " or ".join(levels), student["degree_level"])


def language_rule(student, criteria):
    tests = query(
        """SELECT lr.test_type, lr.min_score, MAX(sl.score) AS score
             FROM criteria_language_req lr
             LEFT JOIN student_language sl
               ON sl.test_type = lr.test_type AND sl.student_id = %s
            WHERE lr.criteria_id = %s
            GROUP BY lr.test_type, lr.min_score""",
        (student["student_id"], criteria["criteria_id"]))
    if not tests:
        return None
    passed = any(t["score"] is not None and t["score"] >= t["min_score"] for t in tests)
    need = " or ".join(f"{t['test_type']} {float(t['min_score']):g}" for t in tests)
    have = ", ".join(f"{t['test_type']} {float(t['score']):g}" for t in tests if t["score"] is not None)
    return ("Language test", passed, need, have or "no matching score")


def evaluate(student_id, scholarship_id):
    student = query_one("SELECT * FROM v_student WHERE student_id=%s", (student_id,))
    criteria = query_one("SELECT * FROM eligibility_criteria WHERE scholarship_id=%s", (scholarship_id,))
    if criteria is None:
        return []
    rules = (gpa_rule, age_rule, gender_rule, degree_rule, language_rule)
    results = [rule(student, criteria) for rule in rules]
    return [row for row in results if row is not None]


def run_check(student_id, scholarship_id):
    rows = evaluate(student_id, scholarship_id)
    failed = [row for row in rows if not row[1]]
    score = round(100 * (len(rows) - len(failed)) / len(rows), 2) if rows else 100
    with transaction():
        check_id = execute(
            """INSERT INTO eligibility_check (student_id, scholarship_id, result, match_score)
               VALUES (%s, %s, %s, %s)""",
            (student_id, scholarship_id, "Not Eligible" if failed else "Eligible", score))
        for row in failed:
            execute("INSERT INTO eligibility_check_failed_criteria VALUES (%s, %s)", (check_id, row[0]))
    return check_id
