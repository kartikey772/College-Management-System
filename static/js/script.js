/* ==========================================================================
   static/js/script.js
   Frontend JavaScript for the College Management System.

   One file serves all four pages. Each page sets a data-page attribute on
   <body>, and the init function for that page runs on DOMContentLoaded:
     data-page="dashboard"   -> templates/index.html
     data-page="students"    -> templates/students.html
     data-page="attendance"  -> templates/attendance.html
     data-page="marks"       -> templates/marks.html
   ========================================================================== */

/* --- Shared helper functions ---------------------------------------------- */

// Escape text from the database before putting it inside HTML.
function escapeHtml(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (ch) {
        return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch];
    });
}

// Show a green (success) or red (error) banner at the top of the page.
function showMessage(text, type) {
    const box = document.getElementById("message");
    if (!box) return;
    box.textContent = text;
    box.className = "alert " + (type === "success" ? "success" : "error");
    box.hidden = false;
}

// Read a JSON response safely (returns {} if the server did not send JSON).
async function readJson(response) {
    try {
        return await response.json();
    } catch (error) {
        return {};
    }
}

// Small wrapper around fetch() that always returns { ok, data }.
async function apiRequest(url, method, body) {
    const options = { method: method, headers: {} };
    if (body !== undefined) {
        if (body instanceof FormData) {
            options.body = body; // Browser sets multipart boundary automatically
        } else {
            options.headers["Content-Type"] = "application/json";
            options.body = JSON.stringify(body);
        }
    }
    try {
        const response = await fetch(url, options);
        const data = await readJson(response);
        return { ok: response.ok, data: data };
    } catch (error) {
        return { ok: false, data: { message: "Network error. Please check the server is running." } };
    }
}

// Render Present / Absent as a colored badge.
function statusBadge(status) {
    const cssClass = String(status).toLowerCase();
    return '<span class="badge ' + escapeHtml(cssClass) + '">' + escapeHtml(status) + "</span>";
}

// Show 80.0 as "80" and 78.5 as "78.5".
function formatNumber(value) {
    const number = Number(value);
    return Number.isFinite(number) ? String(Math.round(number * 100) / 100) : String(value);
}

// Local calendar date in YYYY-MM-DD format (used for the default date input).
function todayString() {
    const now = new Date();
    const month = String(now.getMonth() + 1).padStart(2, "0");
    const day = String(now.getDate()).padStart(2, "0");
    return now.getFullYear() + "-" + month + "-" + day;
}

// Close a modal when clicking on its dark background.
function closeOnBackdrop(modal) {
    modal.addEventListener("click", function (event) {
        if (event.target === modal) modal.hidden = true;
    });
}

/* --- 1. Dashboard (index.html) --------------------------------------------- */

async function initDashboard() {
    const result = await apiRequest("/students", "GET");
    const body = document.getElementById("recentTable");
    if (!result.ok) {
        body.innerHTML = '<tr><td colspan="5" class="empty">Could not load students.</td></tr>';
        return;
    }
    const recent = result.data.students.slice(0, 5);
    if (recent.length === 0) {
        body.innerHTML = '<tr><td colspan="5" class="empty">No students registered yet. Click "+ Add Student" to begin.</td></tr>';
        return;
    }
    body.innerHTML = recent.map(function (s) {
        return "<tr>" +
            "<td>" + escapeHtml(s.roll_number) + "</td>" +
            "<td>" + escapeHtml(s.name) + "</td>" +
            "<td>" + escapeHtml(s.department) + "</td>" +
            "<td>" + escapeHtml(s.semester) + "</td>" +
            "<td>" + escapeHtml(s.email) + "</td>" +
            "</tr>";
    }).join("");
}

/* --- 2. Student Management (students.html) --------------------------------- */

function initStudentsPage() {
    let displayedStudents = []; // Students currently shown in the table

    const addForm = document.getElementById("addStudentForm");
    const editModal = document.getElementById("editModal");
    const editForm = document.getElementById("editForm");
    const searchInput = document.getElementById("searchInput");

    async function loadStudents(keyword) {
        const query = keyword ? "?q=" + encodeURIComponent(keyword) : "";
        const results = await Promise.all([
            apiRequest("/students" + query, "GET"),
            apiRequest("/attendance/summary", "GET"),
            apiRequest("/marks/summary", "GET")
        ]);

        const studentResult = results[0];
        const attStudents = (results[1].ok && results[1].data.students) || {};
        const markStudents = (results[2].ok && results[2].data.students) || {};
        const tableBody = document.getElementById("studentTable");

        if (!studentResult.ok) {
            tableBody.innerHTML = '<tr><td colspan="9" class="empty">Could not load students.</td></tr>';
            return;
        }

        displayedStudents = studentResult.data.students;
        if (displayedStudents.length === 0) {
            const text = keyword ? "No students match your search." : "No students yet. Add your first student above.";
            tableBody.innerHTML = '<tr><td colspan="9" class="empty">' + text + "</td></tr>";
            return;
        }

        tableBody.innerHTML = displayedStudents.map(function (s) {
            const att = attStudents[s.id];
            const mk = markStudents[s.id];
            const attText = att && att.total > 0 ? att.percentage + "%" : "-";
            const markText = mk && mk.count > 0 ? mk.percentage + "%" : "-";
            return "<tr>" +
                "<td>" + s.id + "</td>" +
                "<td>" + escapeHtml(s.name) + "</td>" +
                "<td>" + escapeHtml(s.roll_number) + "</td>" +
                "<td>" + escapeHtml(s.department) + "</td>" +
                "<td>" + escapeHtml(s.semester) + "</td>" +
                "<td>" + escapeHtml(s.email) + "</td>" +
                "<td>" + attText + "</td>" +
                "<td>" + markText + "</td>" +
                '<td><div class="row-actions">' +
                    '<button type="button" class="btn btn-secondary btn-sm" data-action="edit" data-id="' + s.id + '">Edit</button>' +
                    '<button type="button" class="btn btn-danger btn-sm" data-action="delete" data-id="' + s.id + '">Delete</button>' +
                "</div></td>" +
                "</tr>";
        }).join("");
    }

    // Add a new student.
    addForm.addEventListener("submit", async function (event) {
        event.preventDefault();
        const result = await apiRequest("/students", "POST", new FormData(addForm));
        showMessage(result.data.message || "Request failed.", result.ok ? "success" : "error");
        if (result.ok) {
            addForm.reset();
            loadStudents();
        }
    });

    // Search by name or roll number.
    document.getElementById("searchForm").addEventListener("submit", function (event) {
        event.preventDefault();
        loadStudents(searchInput.value.trim());
    });

    document.getElementById("clearSearch").addEventListener("click", function () {
        searchInput.value = "";
        loadStudents();
    });

    // Edit or Delete buttons inside the table.
    document.getElementById("studentTable").addEventListener("click", async function (event) {
        const button = event.target.closest("button[data-action]");
        if (!button) return;
        const id = Number(button.dataset.id);
        const student = displayedStudents.find(function (s) { return s.id === id; });
        if (!student) return;

        if (button.dataset.action === "edit") {
            document.getElementById("editId").value = student.id;
            document.getElementById("editName").value = student.name;
            document.getElementById("editRoll").value = student.roll_number;
            document.getElementById("editDepartment").value = student.department;
            document.getElementById("editSemester").value = student.semester;
            document.getElementById("editEmail").value = student.email;
            editModal.hidden = false;
        } else if (button.dataset.action === "delete") {
            const ok = window.confirm("Delete student " + student.name + " (" + student.roll_number + ")?\nTheir attendance and marks will also be removed.");
            if (!ok) return;
            const result = await apiRequest("/students/" + id + "/delete", "POST");
            showMessage(result.data.message || "Delete failed.", result.ok ? "success" : "error");
            if (result.ok) loadStudents(searchInput.value.trim());
        }
    });

    // Save edits from the modal.
    editForm.addEventListener("submit", async function (event) {
        event.preventDefault();
        const id = document.getElementById("editId").value;
        const result = await apiRequest("/students/" + id + "/edit", "POST", new FormData(editForm));
        showMessage(result.data.message || "Update failed.", result.ok ? "success" : "error");
        if (result.ok) {
            editModal.hidden = true;
            loadStudents(searchInput.value.trim());
        }
    });

    document.getElementById("cancelEdit").addEventListener("click", function () {
        editModal.hidden = true;
    });
    closeOnBackdrop(editModal);
    loadStudents();
}

/* --- 3. Attendance Management (attendance.html) ---------------------------- */

function initAttendancePage() {
    let recordsCache = [];
    const dateInput = document.getElementById("attDate");
    dateInput.value = todayString();

    const editModal = document.getElementById("editAttendanceModal");

    async function loadStudentDropdowns() {
        const result = await apiRequest("/students", "GET");
        if (!result.ok) return;
        const students = result.data.students;
        const options = students.map(function (s) {
            return '<option value="' + s.id + '">' + escapeHtml(s.name) + " (" + escapeHtml(s.roll_number) + ")</option>";
        }).join("");

        document.getElementById("attStudent").innerHTML =
            (students.length ? '<option value="">Select student</option>' : '<option value="">No students registered</option>') + options;
        document.getElementById("filterStudent").innerHTML = '<option value="">All Students</option>' + options;
    }

    async function loadSummary() {
        const result = await apiRequest("/attendance/summary", "GET");
        if (!result.ok) return;
        const overall = result.data.overall;
        document.getElementById("overallAttPct").textContent = overall.percentage + "%";
        document.getElementById("totalPresentCount").textContent = overall.present;
        document.getElementById("totalAbsentCount").textContent = overall.absent;

        const list = result.data.student_list;
        const body = document.getElementById("attSummaryTable");
        if (list.length === 0) {
            body.innerHTML = '<tr><td colspan="6" class="empty">No students registered yet.</td></tr>';
            return;
        }
        body.innerHTML = list.map(function (item) {
            return "<tr>" +
                "<td>" + escapeHtml(item.roll_number) + "</td>" +
                "<td>" + escapeHtml(item.name) + "</td>" +
                "<td>" + item.present + "</td>" +
                "<td>" + item.absent + "</td>" +
                "<td>" + item.total + "</td>" +
                "<td>" + (item.total > 0 ? item.percentage + "%" : "-") + "</td>" +
                "</tr>";
        }).join("");
    }

    async function loadRecords() {
        const params = new URLSearchParams();
        const filterDate = document.getElementById("filterDate").value;
        const filterStudent = document.getElementById("filterStudent").value;
        if (filterDate) params.append("date", filterDate);
        if (filterStudent) params.append("student_id", filterStudent);

        const query = params.toString() ? "?" + params.toString() : "";
        const result = await apiRequest("/attendance" + query, "GET");
        const body = document.getElementById("attendanceTable");

        if (!result.ok) {
            body.innerHTML = '<tr><td colspan="7" class="empty">' + escapeHtml(result.data.message || "Could not load records.") + "</td></tr>";
            return;
        }

        recordsCache = result.data.records;
        if (recordsCache.length === 0) {
            body.innerHTML = '<tr><td colspan="7" class="empty">No attendance records found.</td></tr>';
            return;
        }

        body.innerHTML = recordsCache.map(function (r) {
            return "<tr>" +
                "<td>" + r.id + "</td>" +
                "<td>" + escapeHtml(r.date) + "</td>" +
                "<td>" + escapeHtml(r.roll_number) + "</td>" +
                "<td>" + escapeHtml(r.name) + "</td>" +
                "<td>" + statusBadge(r.status) + "</td>" +
                "<td>" + escapeHtml(r.marked_at) + "</td>" +
                '<td><div class="row-actions">' +
                    '<button type="button" class="btn btn-secondary btn-sm" data-action="edit" data-id="' + r.id + '">Edit</button>' +
                    '<button type="button" class="btn btn-danger btn-sm" data-action="delete" data-id="' + r.id + '">Delete</button>' +
                "</div></td>" +
                "</tr>";
        }).join("");
    }

    function refreshAll() {
        loadSummary();
        loadRecords();
    }

    // Mark attendance (Present or Absent) for the chosen student and date.
    document.getElementById("attendanceForm").addEventListener("submit", async function (event) {
        event.preventDefault();
        const payload = {
            student_id: document.getElementById("attStudent").value,
            date: dateInput.value,
            status: document.getElementById("attStatus").value
        };
        const result = await apiRequest("/attendance", "POST", payload);
        showMessage(result.data.message || "Could not save attendance.", result.ok ? "success" : "error");
        if (result.ok) refreshAll();
    });

    document.getElementById("applyAttFilters").addEventListener("click", loadRecords);
    document.getElementById("filterDate").addEventListener("change", loadRecords);
    document.getElementById("filterStudent").addEventListener("change", loadRecords);
    document.getElementById("clearAttFilters").addEventListener("click", function () {
        document.getElementById("filterDate").value = "";
        document.getElementById("filterStudent").value = "";
        loadRecords();
    });

    // Edit and Delete buttons in the records table.
    document.getElementById("attendanceTable").addEventListener("click", async function (event) {
        const button = event.target.closest("button[data-action]");
        if (!button) return;
        const id = Number(button.dataset.id);
        const record = recordsCache.find(function (r) { return r.id === id; });
        if (!record) return;

        if (button.dataset.action === "edit") {
            document.getElementById("editAttendanceId").value = record.id;
            document.getElementById("editAttendanceInfo").textContent = record.name + " (" + record.roll_number + ")";
            document.getElementById("editAttendanceDate").value = record.date;
            document.getElementById("editAttendanceStatus").value = record.status;
            editModal.hidden = false;
        } else if (button.dataset.action === "delete") {
            const ok = window.confirm("Delete attendance for " + record.name + " on " + record.date + "?");
            if (!ok) return;
            const result = await apiRequest("/attendance/" + id + "/delete", "POST");
            showMessage(result.data.message || "Delete failed.", result.ok ? "success" : "error");
            if (result.ok) refreshAll();
        }
    });

    document.getElementById("editAttendanceForm").addEventListener("submit", async function (event) {
        event.preventDefault();
        const id = document.getElementById("editAttendanceId").value;
        const payload = {
            date: document.getElementById("editAttendanceDate").value,
            status: document.getElementById("editAttendanceStatus").value
        };
        const result = await apiRequest("/attendance/" + id + "/edit", "POST", payload);
        showMessage(result.data.message || "Update failed.", result.ok ? "success" : "error");
        if (result.ok) {
            editModal.hidden = true;
            refreshAll();
        }
    });

    document.getElementById("cancelEditAttendance").addEventListener("click", function () {
        editModal.hidden = true;
    });
    closeOnBackdrop(editModal);

    loadStudentDropdowns();
    refreshAll();
}

/* --- 4. Marks Management (marks.html) -------------------------------------- */

function initMarksPage() {
    let marksCache = [];
    const editModal = document.getElementById("editMarkModal");

    async function loadStudentDropdowns() {
        const result = await apiRequest("/students", "GET");
        if (!result.ok) return;
        const students = result.data.students;
        const options = students.map(function (s) {
            return '<option value="' + s.id + '">' + escapeHtml(s.name) + " (" + escapeHtml(s.roll_number) + ")</option>";
        }).join("");

        document.getElementById("markStudent").innerHTML =
            (students.length ? '<option value="">Select student</option>' : '<option value="">No students registered</option>') + options;
        document.getElementById("filterMarkStudent").innerHTML = '<option value="">All Students</option>' + options;
    }

    async function loadSummary() {
        const results = await Promise.all([
            apiRequest("/students", "GET"),
            apiRequest("/marks/summary", "GET")
        ]);
        const body = document.getElementById("marksSummaryTable");
        if (!results[0].ok || !results[1].ok) {
            body.innerHTML = '<tr><td colspan="6" class="empty">Could not load summary.</td></tr>';
            return;
        }
        const students = results[0].data.students;
        const totals = results[1].data.students;

        if (students.length === 0) {
            body.innerHTML = '<tr><td colspan="6" class="empty">No students registered yet.</td></tr>';
            return;
        }

        body.innerHTML = students.map(function (s) {
            const info = totals[s.id];
            const count = info ? info.count : 0;
            const obtained = info ? formatNumber(info.total_obtained) : "0";
            const max = info ? formatNumber(info.total_max) : "0";
            const pct = count > 0 ? info.percentage + "%" : "-";
            return "<tr>" +
                "<td>" + escapeHtml(s.roll_number) + "</td>" +
                "<td>" + escapeHtml(s.name) + "</td>" +
                "<td>" + count + "</td>" +
                "<td>" + obtained + "</td>" +
                "<td>" + max + "</td>" +
                "<td><span class='badge'>" + pct + "</span></td>" +
                "</tr>";
        }).join("");
    }

    async function loadMarks() {
        const studentId = document.getElementById("filterMarkStudent").value;
        const query = studentId ? "?student_id=" + encodeURIComponent(studentId) : "";
        const result = await apiRequest("/marks" + query, "GET");
        const body = document.getElementById("marksTable");
        const banner = document.getElementById("studentTotalBanner");

        if (!result.ok) {
            body.innerHTML = '<tr><td colspan="8" class="empty">Could not load marks.</td></tr>';
            banner.hidden = true;
            return;
        }

        marksCache = result.data.records;

        // Show total and percentage banner when viewing one student's marks.
        if (studentId && result.data.student_total) {
            const total = result.data.student_total;
            const label = marksCache.length > 0
                ? marksCache[0].name + " (" + marksCache[0].roll_number + ")"
                : (document.getElementById("filterMarkStudent").selectedOptions[0].textContent || "Student");
            document.getElementById("bannerStudentName").textContent = label;
            document.getElementById("bannerTotalMarks").textContent = formatNumber(total.total_obtained) + " / " + formatNumber(total.total_max);
            document.getElementById("bannerPercentage").textContent = total.percentage + "%";
            banner.hidden = false;
        } else {
            banner.hidden = true;
        }

        if (marksCache.length === 0) {
            body.innerHTML = '<tr><td colspan="8" class="empty">No marks records found.</td></tr>';
            return;
        }

        body.innerHTML = marksCache.map(function (r) {
            return "<tr>" +
                "<td>" + r.id + "</td>" +
                "<td>" + escapeHtml(r.name) + "</td>" +
                "<td>" + escapeHtml(r.roll_number) + "</td>" +
                "<td>" + escapeHtml(r.subject) + "</td>" +
                "<td>" + formatNumber(r.marks_obtained) + "</td>" +
                "<td>" + formatNumber(r.max_marks) + "</td>" +
                "<td>" + r.percentage + "%</td>" +
                '<td><div class="row-actions">' +
                    '<button type="button" class="btn btn-secondary btn-sm" data-action="edit" data-id="' + r.id + '">Edit</button>' +
                    '<button type="button" class="btn btn-danger btn-sm" data-action="delete" data-id="' + r.id + '">Delete</button>' +
                "</div></td>" +
                "</tr>";
        }).join("");
    }

    // Save marks for a student and subject.
    document.getElementById("addMarkForm").addEventListener("submit", async function (event) {
        event.preventDefault();
        const form = document.getElementById("addMarkForm");
        const payload = {
            student_id: document.getElementById("markStudent").value,
            subject: document.getElementById("markSubject").value,
            max_marks: document.getElementById("markMax").value,
            marks_obtained: document.getElementById("markObtained").value
        };
        const result = await apiRequest("/marks", "POST", payload);
        showMessage(result.data.message || "Could not save marks.", result.ok ? "success" : "error");
        if (result.ok) {
            const studentSelect = document.getElementById("markStudent");
            form.reset();
            document.getElementById("markMax").value = "100";
            studentSelect.value = payload.student_id;
            loadSummary();
            loadMarks();
        }
    });

    document.getElementById("applyMarkFilter").addEventListener("click", loadMarks);
    document.getElementById("filterMarkStudent").addEventListener("change", loadMarks);
    document.getElementById("clearMarkFilter").addEventListener("click", function () {
        document.getElementById("filterMarkStudent").value = "";
        loadMarks();
    });

    // Edit and Delete buttons in the marks table.
    document.getElementById("marksTable").addEventListener("click", async function (event) {
        const button = event.target.closest("button[data-action]");
        if (!button) return;
        const id = Number(button.dataset.id);
        const record = marksCache.find(function (r) { return r.id === id; });
        if (!record) return;

        if (button.dataset.action === "edit") {
            document.getElementById("editMarkId").value = record.id;
            document.getElementById("editMarkInfo").textContent = record.name + " (" + record.roll_number + ")";
            document.getElementById("editMarkSubject").value = record.subject;
            document.getElementById("editMarkObtained").value = formatNumber(record.marks_obtained);
            document.getElementById("editMarkMax").value = formatNumber(record.max_marks);
            editModal.hidden = false;
        } else if (button.dataset.action === "delete") {
            const ok = window.confirm("Delete " + record.subject + " marks for " + record.name + "?");
            if (!ok) return;
            const result = await apiRequest("/marks/" + id + "/delete", "POST");
            showMessage(result.data.message || "Delete failed.", result.ok ? "success" : "error");
            if (result.ok) {
                loadSummary();
                loadMarks();
            }
        }
    });

    document.getElementById("editMarkForm").addEventListener("submit", async function (event) {
        event.preventDefault();
        const id = document.getElementById("editMarkId").value;
        const payload = {
            subject: document.getElementById("editMarkSubject").value,
            marks_obtained: document.getElementById("editMarkObtained").value,
            max_marks: document.getElementById("editMarkMax").value
        };
        const result = await apiRequest("/marks/" + id + "/edit", "POST", payload);
        showMessage(result.data.message || "Update failed.", result.ok ? "success" : "error");
        if (result.ok) {
            editModal.hidden = true;
            loadSummary();
            loadMarks();
        }
    });

    document.getElementById("cancelEditMark").addEventListener("click", function () {
        editModal.hidden = true;
    });
    closeOnBackdrop(editModal);

    loadStudentDropdowns();
    loadSummary();
    loadMarks();
}

/* --- Start the right page script ------------------------------------------- */

document.addEventListener("DOMContentLoaded", function () {
    const page = document.body.dataset.page;
    if (page === "dashboard") initDashboard();
    else if (page === "students") initStudentsPage();
    else if (page === "attendance") initAttendancePage();
    else if (page === "marks") initMarksPage();
});
