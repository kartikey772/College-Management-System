"""
app.py

Main Flask application for the College Management System.
Modules:
1. Student Management
2. Attendance Management
3. Marks Management
Plus a dashboard summarising all three.

Run with:
    venv\\Scripts\\python.exe app.py
"""

import math
import re
import sqlite3
from datetime import datetime

from flask import Flask, jsonify, redirect, render_template, request, url_for

from database.db import get_connection, init_db

app = Flask(__name__)

# Make sure the SQLite database and tables exist on startup.
init_db()

VALID_ATTENDANCE_STATUS = ("Present", "Absent")


# ---------------------------------------------------------------------------
# Helper functions (input reading, validation and calculations)
# ---------------------------------------------------------------------------

def get_input_data():
    """Read values submitted from an HTML form OR a JSON request."""
    if request.is_json:
        body = request.get_json(silent=True)
        return body if isinstance(body, dict) else {}
    return request.form


def tidy_number(value):
    """Return whole numbers as int (80 instead of 80.0) for cleaner display."""
    number = float(value)
    return int(number) if number.is_integer() else round(number, 2)


def validate_student(data, existing=None):
    """Validate student fields and return (cleaned_data, error_message)."""
    name = str(data.get("name") or "").strip()
    roll_number = str(data.get("roll_number") or "").strip()
    department = str(data.get("department") or "").strip()
    email = str(data.get("email") or "").strip()
    semester_text = str(data.get("semester") or "").strip()

    if not name:
        return None, "Name is required."
    if not roll_number:
        return None, "Roll number is required."
    if not department:
        return None, "Department is required."
    if not email:
        return None, "Email is required."
    if not re.fullmatch(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        return None, "Please enter a valid email address."
    try:
        semester = int(semester_text)
    except ValueError:
        return None, "Semester must be a whole number between 1 and 8."
    if not 1 <= semester <= 8:
        return None, "Semester must be between 1 and 8."

    # Phone is not part of the new form, but existing phone numbers are kept.
    phone = existing["phone"] if existing is not None else ""

    return {
        "name": name,
        "roll_number": roll_number,
        "department": department,
        "semester": semester,
        "email": email,
        "phone": phone,
    }, None


def validate_date(text):
    """Validate a YYYY-MM-DD date string."""
    text = str(text or "").strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return None, "Please choose a valid date."
    try:
        datetime.strptime(text, "%Y-%m-%d")
    except ValueError:
        return None, "Please choose a valid calendar date."
    return text, None


def validate_status(status):
    """Validate attendance status (Present or Absent)."""
    status = str(status or "").strip()
    if status not in VALID_ATTENDANCE_STATUS:
        return None, "Status must be Present or Absent."
    return status, None


def find_student(conn, student_id):
    """Fetch a single student row (or None)."""
    return conn.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()


def duplicate_roll_exists(conn, roll_number, exclude_id=None):
    """Check whether a roll number is already used by another student."""
    if exclude_id is None:
        row = conn.execute("SELECT id FROM students WHERE roll_number = ?", (roll_number,)).fetchone()
    else:
        row = conn.execute(
            "SELECT id FROM students WHERE roll_number = ? AND id != ?",
            (roll_number, exclude_id),
        ).fetchone()
    return row is not None


def student_marks_total(conn, student_id):
    """Return a student's total obtained marks, total maximum marks and percentage."""
    row = conn.execute(
        """SELECT COALESCE(SUM(marks_obtained), 0) AS obtained,
                  COALESCE(SUM(max_marks), 0) AS max_marks,
                  COUNT(*) AS count
           FROM marks WHERE student_id = ?""",
        (student_id,),
    ).fetchone()
    percentage = round(row["obtained"] / row["max_marks"] * 100, 1) if row["max_marks"] else 0
    return {
        "total_obtained": tidy_number(row["obtained"]),
        "total_max": tidy_number(row["max_marks"]),
        "percentage": percentage,
        "count": row["count"],
    }


def get_attendance_summary():
    """Calculate overall and per-student attendance percentages."""
    conn = get_connection()
    try:
        rows = conn.execute(
            """SELECT s.id AS student_id, s.name, s.roll_number,
                      SUM(CASE WHEN a.status = 'Present' THEN 1 ELSE 0 END) AS present,
                      SUM(CASE WHEN a.status = 'Absent' THEN 1 ELSE 0 END) AS absent,
                      COUNT(a.id) AS total
               FROM students s
               LEFT JOIN attendance a ON a.student_id = s.id
               GROUP BY s.id
               ORDER BY s.name"""
        ).fetchall()
        per_student = {}
        student_list = []
        for row in rows:
            total = row["total"]
            percentage = round(row["present"] / total * 100, 1) if total else 0
            item = {
                "student_id": row["student_id"],
                "name": row["name"],
                "roll_number": row["roll_number"],
                "present": row["present"],
                "absent": row["absent"],
                "total": total,
                "percentage": percentage,
            }
            per_student[row["student_id"]] = item
            student_list.append(item)

        totals = conn.execute(
            """SELECT COUNT(*) AS total,
                      SUM(CASE WHEN status = 'Present' THEN 1 ELSE 0 END) AS present,
                      SUM(CASE WHEN status = 'Absent' THEN 1 ELSE 0 END) AS absent
               FROM attendance"""
        ).fetchone()
        total_records = totals["total"] or 0
        present = totals["present"] or 0
        return {
            "overall": {
                "total": total_records,
                "present": present,
                "absent": totals["absent"] or 0,
                "percentage": round(present / total_records * 100, 1) if total_records else 0,
            },
            "students": per_student,
            "student_list": student_list,
        }
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Page routes (HTML via Jinja2 templates)
# ---------------------------------------------------------------------------

@app.route("/")
def home():
    """Dashboard with the 5 key statistics calculated from SQLite."""
    conn = get_connection()
    try:
        today = datetime.now().strftime("%Y-%m-%d")
        total_students = conn.execute("SELECT COUNT(*) AS c FROM students").fetchone()["c"]
        today_present = conn.execute(
            "SELECT COUNT(*) AS c FROM attendance WHERE date = ? AND status = 'Present'", (today,)
        ).fetchone()["c"]
        today_absent = conn.execute(
            "SELECT COUNT(*) AS c FROM attendance WHERE date = ? AND status = 'Absent'", (today,)
        ).fetchone()["c"]
        total_marks = conn.execute("SELECT COUNT(*) AS c FROM marks").fetchone()["c"]
        att = conn.execute(
            """SELECT COUNT(*) AS total,
                      SUM(CASE WHEN status = 'Present' THEN 1 ELSE 0 END) AS present
               FROM attendance"""
        ).fetchone()
        att_total = att["total"] or 0
        overall_pct = round((att["present"] or 0) / att_total * 100, 1) if att_total else 0

        stats = {
            "total_students": total_students,
            "today_present": today_present,
            "today_absent": today_absent,
            "total_marks": total_marks,
            "overall_attendance": tidy_number(overall_pct),
        }
        return render_template("index.html", stats=stats, today=today)
    finally:
        conn.close()


@app.route("/students/view")
def students_page():
    """Serve the Student Management page."""
    return render_template("students.html")


@app.route("/students/add")
def add_student_page():
    """Keep the old Add Student URL working (add form is on the Students page)."""
    return redirect(url_for("students_page"))


@app.route("/attendance/page")
def attendance_page():
    """Serve the Attendance Management page."""
    return render_template("attendance.html")


@app.route("/marks/page")
def marks_page():
    """Serve the Marks Management page."""
    return render_template("marks.html")


# ---------------------------------------------------------------------------
# Student Management API
# ---------------------------------------------------------------------------

@app.route("/students", methods=["GET"])
def get_all_students():
    """Return all students, or search by name / roll number (?q= or ?search=)."""
    keyword = (request.args.get("q") or request.args.get("search") or "").strip()
    conn = get_connection()
    try:
        if keyword:
            like = f"%{keyword}%"
            rows = conn.execute(
                """SELECT * FROM students
                   WHERE name LIKE ? OR roll_number LIKE ?
                   ORDER BY id DESC""",
                (like, like),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM students ORDER BY id DESC").fetchall()
        students = [dict(row) for row in rows]
        return jsonify({"students": students, "count": len(students)})
    finally:
        conn.close()


@app.route("/students/search", methods=["GET"])
def search_students():
    """Search students by name or roll number using ?q=."""
    keyword = request.args.get("q", "").strip()
    if not keyword:
        return jsonify({"message": "Please enter a name or roll number to search."}), 400
    like = f"%{keyword}%"
    conn = get_connection()
    try:
        rows = conn.execute(
            """SELECT * FROM students
               WHERE name LIKE ? OR roll_number LIKE ?
               ORDER BY id DESC""",
            (like, like),
        ).fetchall()
        return jsonify({"students": [dict(r) for r in rows], "count": len(rows)})
    finally:
        conn.close()


@app.route("/students", methods=["POST"])
def add_student():
    """Add a new student record."""
    cleaned, error = validate_student(get_input_data())
    if error:
        return jsonify({"message": error}), 400

    conn = get_connection()
    try:
        if duplicate_roll_exists(conn, cleaned["roll_number"]):
            return jsonify({"message": f"Roll number '{cleaned['roll_number']}' already exists."}), 409

        with conn:
            cursor = conn.execute(
                """INSERT INTO students (name, roll_number, department, semester, email, phone)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (cleaned["name"], cleaned["roll_number"], cleaned["department"],
                 cleaned["semester"], cleaned["email"], cleaned["phone"]),
            )
        row = find_student(conn, cursor.lastrowid)
        return jsonify({"message": "Student added successfully.", "student": dict(row)}), 201
    except sqlite3.IntegrityError:
        return jsonify({"message": "Roll number already exists."}), 409
    finally:
        conn.close()


@app.route("/students/<int:student_id>", methods=["GET"])
def get_student(student_id):
    """Get one student record by id."""
    conn = get_connection()
    try:
        row = find_student(conn, student_id)
        if row is None:
            return jsonify({"message": "Student not found."}), 404
        return jsonify({"student": dict(row)})
    finally:
        conn.close()


@app.route("/students/<int:student_id>/edit", methods=["POST"])
def edit_student(student_id):
    """Update a student's details."""
    conn = get_connection()
    try:
        existing = find_student(conn, student_id)
        if existing is None:
            return jsonify({"message": "Student not found."}), 404

        cleaned, error = validate_student(get_input_data(), existing=existing)
        if error:
            return jsonify({"message": error}), 400
        if duplicate_roll_exists(conn, cleaned["roll_number"], exclude_id=student_id):
            return jsonify({"message": f"Roll number '{cleaned['roll_number']}' already belongs to another student."}), 409

        with conn:
            conn.execute(
                """UPDATE students
                   SET name = ?, roll_number = ?, department = ?, semester = ?, email = ?
                   WHERE id = ?""",
                (cleaned["name"], cleaned["roll_number"], cleaned["department"],
                 cleaned["semester"], cleaned["email"], student_id),
            )
        row = find_student(conn, student_id)
        return jsonify({"message": "Student updated successfully.", "student": dict(row)})
    finally:
        conn.close()


@app.route("/students/<int:student_id>/delete", methods=["POST"])
def delete_student(student_id):
    """Delete a student (their attendance and marks are also removed cleanly)."""
    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute("DELETE FROM students WHERE id = ?", (student_id,))
        if cursor.rowcount == 0:
            return jsonify({"message": "Student not found."}), 404
        return jsonify({"message": "Student deleted successfully."})
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Attendance Management API
# ---------------------------------------------------------------------------

@app.route("/attendance", methods=["GET"])
def get_attendance():
    """View attendance records, optionally filtered by ?date= and ?student_id=."""
    date_text = request.args.get("date", "").strip()
    if date_text:
        date_text, error = validate_date(date_text)
        if error:
            return jsonify({"message": error}), 400

    raw_student = request.args.get("student_id", "").strip()
    student_id = None
    if raw_student:
        try:
            student_id = int(raw_student)
        except ValueError:
            return jsonify({"message": "Invalid student id."}), 400

    sql = """SELECT attendance.id, attendance.student_id, attendance.date,
                    attendance.status, attendance.marked_at,
                    students.name, students.roll_number
             FROM attendance
             JOIN students ON students.id = attendance.student_id
             WHERE 1 = 1"""
    params = []
    if date_text:
        sql += " AND attendance.date = ?"
        params.append(date_text)
    if student_id is not None:
        sql += " AND attendance.student_id = ?"
        params.append(student_id)
    sql += " ORDER BY attendance.date DESC, attendance.id DESC"

    conn = get_connection()
    try:
        rows = conn.execute(sql, tuple(params)).fetchall()
        return jsonify({"records": [dict(r) for r in rows], "count": len(rows)})
    finally:
        conn.close()


@app.route("/attendance/summary", methods=["GET"])
def get_attendance_summary_route():
    """Return overall and per-student attendance percentages."""
    return jsonify(get_attendance_summary())


@app.route("/attendance", methods=["POST"])
def save_attendance():
    """
    Mark a student Present or Absent on a date.
    The UNIQUE(student_id, date) constraint + ON CONFLICT prevents duplicates:
    marking the same student again on the same date updates that one record.
    """
    data = get_input_data()
    date_text, error = validate_date(data.get("date"))
    if error:
        return jsonify({"message": error}), 400
    status, error = validate_status(data.get("status"))
    if error:
        return jsonify({"message": error}), 400
    try:
        student_id = int(data.get("student_id"))
    except (TypeError, ValueError):
        return jsonify({"message": "Please select a student."}), 400

    conn = get_connection()
    try:
        if find_student(conn, student_id) is None:
            return jsonify({"message": "Student not found."}), 404

        with conn:
            conn.execute(
                """INSERT INTO attendance (student_id, date, status)
                   VALUES (?, ?, ?)
                   ON CONFLICT(student_id, date)
                   DO UPDATE SET status = excluded.status,
                                 marked_at = datetime('now', 'localtime')""",
                (student_id, date_text, status),
            )
        row = conn.execute(
            """SELECT attendance.id, attendance.student_id, attendance.date,
                      attendance.status, attendance.marked_at, students.name, students.roll_number
               FROM attendance
               JOIN students ON students.id = attendance.student_id
               WHERE attendance.student_id = ? AND attendance.date = ?""",
            (student_id, date_text),
        ).fetchone()
        return jsonify({"message": "Attendance saved successfully.", "record": dict(row)}), 201
    finally:
        conn.close()


@app.route("/attendance/<int:record_id>/edit", methods=["POST"])
def edit_attendance(record_id):
    """Edit an attendance record's status (or date)."""
    data = get_input_data()
    status, error = validate_status(data.get("status"))
    if error:
        return jsonify({"message": error}), 400

    conn = get_connection()
    try:
        existing = conn.execute("SELECT * FROM attendance WHERE id = ?", (record_id,)).fetchone()
        if existing is None:
            return jsonify({"message": "Attendance record not found."}), 404

        date_text = existing["date"]
        if data.get("date"):
            date_text, error = validate_date(data.get("date"))
            if error:
                return jsonify({"message": error}), 400

        clash = conn.execute(
            "SELECT id FROM attendance WHERE student_id = ? AND date = ? AND id != ?",
            (existing["student_id"], date_text, record_id),
        ).fetchone()
        if clash:
            return jsonify({"message": "Attendance already exists for this student on that date."}), 409

        with conn:
            conn.execute(
                """UPDATE attendance
                   SET status = ?, date = ?, marked_at = datetime('now', 'localtime')
                   WHERE id = ?""",
                (status, date_text, record_id),
            )
        return jsonify({"message": "Attendance updated successfully."})
    finally:
        conn.close()


@app.route("/attendance/<int:record_id>/delete", methods=["POST"])
def delete_attendance(record_id):
    """Delete an attendance record."""
    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute("DELETE FROM attendance WHERE id = ?", (record_id,))
        if cursor.rowcount == 0:
            return jsonify({"message": "Attendance record not found."}), 404
        return jsonify({"message": "Attendance record deleted successfully."})
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Marks Management API
# ---------------------------------------------------------------------------

def validate_marks(data):
    """Validate subject name, maximum marks and obtained marks."""
    subject = str(data.get("subject") or "").strip()
    if not subject:
        return None, "Subject name is required."
    try:
        max_marks = float(data.get("max_marks"))
        marks_obtained = float(data.get("marks_obtained"))
    except (TypeError, ValueError):
        return None, "Marks must be valid numbers."
    if not math.isfinite(max_marks) or max_marks <= 0:
        return None, "Maximum marks must be greater than 0."
    if not math.isfinite(marks_obtained) or marks_obtained < 0:
        return None, "Obtained marks cannot be negative."
    if marks_obtained > max_marks:
        return None, "Obtained marks cannot exceed maximum marks."

    try:
        student_id = int(data.get("student_id"))
    except (TypeError, ValueError):
        return None, "Please select a student."

    return {
        "student_id": student_id,
        "subject": subject,
        "exam": str(data.get("exam") or "General").strip() or "General",
        "max_marks": tidy_number(max_marks),
        "marks_obtained": tidy_number(marks_obtained),
    }, None


def fetch_marks_rows(student_id=None):
    """Fetch marks joined with student names (newest first)."""
    sql = """SELECT marks.id, marks.student_id, marks.subject, marks.max_marks,
                    marks.marks_obtained, marks.marked_at, students.name, students.roll_number,
                    ROUND(marks.marks_obtained / marks.max_marks * 100, 1) AS percentage
             FROM marks
             JOIN students ON students.id = marks.student_id"""
    params = []
    if student_id is not None:
        sql += " WHERE marks.student_id = ?"
        params.append(student_id)
    sql += " ORDER BY marks.id DESC"
    conn = get_connection()
    try:
        rows = conn.execute(sql, tuple(params)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


@app.route("/marks", methods=["GET"])
def get_marks():
    """View marks records (optionally student-wise with ?student_id=)."""
    raw_student = request.args.get("student_id", "").strip()
    student_id = None
    if raw_student:
        try:
            student_id = int(raw_student)
        except ValueError:
            return jsonify({"message": "Invalid student id."}), 400

    records = fetch_marks_rows(student_id)
    student_total = None
    if student_id is not None:
        conn = get_connection()
        try:
            student_total = student_marks_total(conn, student_id)
        finally:
            conn.close()
    return jsonify({"records": records, "count": len(records), "student_total": student_total})


@app.route("/marks/summary", methods=["GET"])
def get_marks_summary():
    """Return total marks records and student-wise totals."""
    conn = get_connection()
    try:
        total_records = conn.execute("SELECT COUNT(*) AS c FROM marks").fetchone()["c"]
        ids = [r["id"] for r in conn.execute("SELECT id FROM students").fetchall()]
        students = {sid: student_marks_total(conn, sid) for sid in ids}
        return jsonify({"total_records": total_records, "students": students})
    finally:
        conn.close()


@app.route("/marks", methods=["POST"])
def add_marks():
    """Add marks for a student. Re-adding the same subject updates its marks."""
    cleaned, error = validate_marks(get_input_data())
    if error:
        return jsonify({"message": error}), 400

    conn = get_connection()
    try:
        if find_student(conn, cleaned["student_id"]) is None:
            return jsonify({"message": "Student not found."}), 404

        with conn:
            conn.execute(
                """INSERT INTO marks (student_id, subject, exam, marks_obtained, max_marks)
                   VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(student_id, subject, exam)
                   DO UPDATE SET marks_obtained = excluded.marks_obtained,
                                 max_marks = excluded.max_marks,
                                 marked_at = datetime('now', 'localtime')""",
                (cleaned["student_id"], cleaned["subject"], cleaned["exam"],
                 cleaned["marks_obtained"], cleaned["max_marks"]),
            )
        return jsonify({
            "message": "Marks saved successfully.",
            "student_total": student_marks_total(conn, cleaned["student_id"]),
        }), 201
    finally:
        conn.close()


@app.route("/marks/<int:record_id>/edit", methods=["POST"])
def edit_marks(record_id):
    """Update an existing marks record."""
    conn = get_connection()
    try:
        existing = conn.execute("SELECT * FROM marks WHERE id = ?", (record_id,)).fetchone()
        if existing is None:
            return jsonify({"message": "Marks record not found."}), 404

        # Allow partial updates (e.g. editing only obtained marks).
        merged = {
            "student_id": get_input_data().get("student_id", existing["student_id"]),
            "subject": get_input_data().get("subject", existing["subject"]),
            "exam": existing["exam"],
            "marks_obtained": get_input_data().get("marks_obtained", existing["marks_obtained"]),
            "max_marks": get_input_data().get("max_marks", existing["max_marks"]),
        }
        cleaned, error = validate_marks(merged)
        if error:
            return jsonify({"message": error}), 400
        if find_student(conn, cleaned["student_id"]) is None:
            return jsonify({"message": "Student not found."}), 404

        clash = conn.execute(
            """SELECT id FROM marks
               WHERE student_id = ? AND subject = ? AND exam = ? AND id != ?""",
            (cleaned["student_id"], cleaned["subject"], cleaned["exam"], record_id),
        ).fetchone()
        if clash:
            return jsonify({"message": f"Marks for '{cleaned['subject']}' already exist for this student."}), 409

        with conn:
            conn.execute(
                """UPDATE marks
                   SET student_id = ?, subject = ?, marks_obtained = ?, max_marks = ?
                   WHERE id = ?""",
                (cleaned["student_id"], cleaned["subject"], cleaned["marks_obtained"],
                 cleaned["max_marks"], record_id),
            )
        return jsonify({"message": "Marks updated successfully."})
    finally:
        conn.close()


@app.route("/marks/<int:record_id>/delete", methods=["POST"])
def delete_marks(record_id):
    """Delete a marks record."""
    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute("DELETE FROM marks WHERE id = ?", (record_id,))
        if cursor.rowcount == 0:
            return jsonify({"message": "Marks record not found."}), 404
        return jsonify({"message": "Marks record deleted successfully."})
    finally:
        conn.close()


if __name__ == "__main__":
    # debug=False keeps the server stable while you use it.
    app.run(debug=False, port=5000)
