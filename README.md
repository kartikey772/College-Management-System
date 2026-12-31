# College Management System

A simple, clean and fully functional College Management System built with **Python, Flask, SQLite, HTML, CSS, JavaScript and Jinja2**.

It contains three connected modules plus a dashboard:
1. **Student Management** — add, view, search (by name or roll number), edit and delete students.
2. **Attendance Management** — mark **Present** or **Absent** for a student on a date, view/filter records, edit/delete entries, automatic attendance percentages, and duplicate prevention per student per date.
3. **Marks Management** — enter subject name, maximum marks and obtained marks, view/edit/delete marks, automatic totals and percentages, and student-wise marks display.
4. **Dashboard** — total students, today's present, today's absent, total marks records, and overall attendance percentage, plus recently added students.

---

## Project Structure

```
Project1/
├── app.py                  # Flask app: page routes, API routes and input validation
├── requirements.txt        # Python dependencies (Flask)
├── README.md               # Setup and usage guide
├── database/
│   ├── db.py               # SQLite connection, table creation and safe column migration
│   └── students.db         # SQLite database file (auto-created on first run)
├── templates/
│   ├── index.html          # Dashboard page
│   ├── students.html       # Student Management page
│   ├── attendance.html     # Attendance Management page
│   └── marks.html          # Marks Management page
└── static/
    ├── style.css           # Responsive styles, cards, tables, forms and modals
    └── js/
        └── script.js       # Frontend interactions for all four pages
```

---

## How to Run

A virtual environment (`venv`) with Flask is already set up in this folder.

1. Open PowerShell in `C:\Users\LENOVO\Desktop\Project1`.
2. Run:

   ```powershell
   venv\Scripts\python.exe app.py
   ```

   (If setting up on a new machine: run `py -m venv venv`, then `venv\Scripts\python.exe -m pip install -r requirements.txt`, then the command above.)

3. Open your browser at **http://127.0.0.1:5000**.

The database and tables are created automatically on startup. If an older database has a `course` column, it is renamed to `department` automatically without losing any rows.

---

## Features Summary

### Student Management (`/students/view`)
- Fields: **Name, Roll Number, Department, Semester (1–8), Email**.
- Search box filters by name or roll number (`GET /students?q=...` or `GET /students/search?q=...`).
- Edit opens a modal; Delete asks for confirmation.
- Validation: all fields required, valid email format, semester between 1 and 8, duplicate roll numbers rejected (`409`).
- Deleting a student also removes their attendance and marks rows (`ON DELETE CASCADE` with `PRAGMA foreign_keys = ON`).

### Attendance Management (`/attendance/page`)
- Select a student, pick a date (defaults to today), choose **Present** or **Absent**.
- Database `UNIQUE(student_id, date)` constraint + `ON CONFLICT` upsert guarantees **no duplicate attendance for the same student on the same date** — re-saving updates the existing record.
- Filter records by date and/or student; edit or delete individual records with confirmation.
- Automatic per-student attendance % (`Present / (Present + Absent) × 100`) and overall attendance %.

### Marks Management (`/marks/page`)
- Select a student, enter subject name, maximum marks and obtained marks.
- Validation: subject required, maximum marks > 0, obtained marks between 0 and maximum marks, student must exist.
- Total marks and percentage are calculated automatically per student (`SUM(obtained) / SUM(max) × 100`).
- Student-wise summary table and a per-student filter showing total marks and percentage; edit and delete with confirmation.

### Dashboard (`/`)
Shows five live statistics computed from SQLite:
- Total students
- Today's present students
- Today's absent students
- Total marks records
- Overall attendance percentage

Plus a "Recently Added Students" preview table.
