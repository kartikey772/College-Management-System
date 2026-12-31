"""
database/db.py

Handles the SQLite database for the College Management System:
1. Finds (or creates) the database folder and file.
2. Opens connections with foreign keys enabled.
3. Creates the students, attendance and marks tables automatically.
4. Upgrades the old `course` column to `department` without losing any records.

Run directly to test database setup:
    py database/db.py
"""

import os
import sqlite3

# Paths work no matter which folder the app is started from.
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_FOLDER = os.path.join(PROJECT_ROOT, "database")
DEFAULT_DB_PATH = os.path.join(DB_FOLDER, "students.db")

# Kept as DB_PATH name for compatibility with existing scripts.
DB_PATH = DEFAULT_DB_PATH


def get_db_path():
    """Return the active database path (tests can override SMS_DB_PATH)."""
    return os.environ.get("SMS_DB_PATH", DEFAULT_DB_PATH)


def get_connection():
    """Open and return a SQLite connection with named-column rows."""
    db_path = get_db_path()
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path, timeout=10)
    conn.row_factory = sqlite3.Row
    # Enforce foreign keys so deleting a student cleans up their related rows.
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Create missing tables and apply safe, non-destructive upgrades."""
    conn = get_connection()
    try:
        # Upgrade the earlier `course` column name to `department` in place.
        # Existing values (e.g. BCA, Btech AIML) and rows stay exactly as they were.
        columns = [row[1] for row in conn.execute("PRAGMA table_info(students)").fetchall()]
        if "course" in columns and "department" not in columns:
            with conn:
                conn.execute("ALTER TABLE students RENAME COLUMN course TO department")
        if columns and "phone" not in columns:
            with conn:
                conn.execute("ALTER TABLE students ADD COLUMN phone TEXT NOT NULL DEFAULT ''")

        with conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS students (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    roll_number TEXT NOT NULL UNIQUE,
                    department TEXT NOT NULL,
                    semester INTEGER NOT NULL,
                    email TEXT NOT NULL,
                    phone TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
                )
                """
            )
            # UNIQUE(student_id, date) prevents duplicate attendance for a date.
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS attendance (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id INTEGER NOT NULL,
                    date TEXT NOT NULL,
                    status TEXT NOT NULL CHECK (status IN ('Present', 'Absent')),
                    marked_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
                    UNIQUE (student_id, date),
                    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
                )
                """
            )
            # UNIQUE(student_id, subject, exam) avoids duplicate subject entries.
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS marks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id INTEGER NOT NULL,
                    subject TEXT NOT NULL,
                    exam TEXT NOT NULL DEFAULT 'General',
                    marks_obtained REAL NOT NULL,
                    max_marks REAL NOT NULL DEFAULT 100,
                    marked_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
                    UNIQUE (student_id, subject, exam),
                    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
                )
                """
            )
    finally:
        conn.close()


if __name__ == "__main__":
    init_db()
    print("Database is ready at:", get_db_path())
