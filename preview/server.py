#!/usr/bin/env python3
"""
Runnable Local Concept Preview for Employee Management Portal
Mirrors the ASP.NET MVC 5 controllers, 5-role authorization filters,
Forms-style cookie authentication, server-side DataAnnotations validation,
and normalized 3NF SQL Server schema using Python stdlib + SQLite.
"""
import base64
import hashlib
import hmac
import html
import http.cookies
import http.server
import json
import os
import re
import secrets
import sqlite3
import urllib.parse
from datetime import date, datetime, timezone

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PREVIEW_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(PREVIEW_DIR, "portal.db")
CONTENT_DIR = os.path.join(ROOT_DIR, "EmployeeManagementPortal", "Content")
SCRIPTS_DIR = os.path.join(ROOT_DIR, "EmployeeManagementPortal", "Scripts")

COOKIE_NAME = ".EMPPORTAL_AUTH"
SERVER_SECRET = os.environ.get("PORTAL_SECRET", "dev-local-secret-change-in-prod").encode("utf-8")


def hash_password(password: str, salt_b64: str | None = None) -> tuple[str, str]:
    salt = base64.b64decode(salt_b64) if salt_b64 else secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100000)
    return base64.b64encode(dk).decode("ascii"), base64.b64encode(salt).decode("ascii")


def verify_password(password: str, stored_hash: str, stored_salt: str) -> bool:
    actual_hash, _ = hash_password(password, stored_salt)
    return hmac.compare_digest(actual_hash, stored_hash)


def sign_session(user_id: int, username: str, role_name: str, full_name: str, csrf_token: str) -> str:
    payload = json.dumps({
        "uid": user_id,
        "un": username,
        "role": role_name,
        "name": full_name,
        "csrf": csrf_token,
        "exp": int(datetime.now(timezone.utc).timestamp()) + 28800,
    }, separators=(",", ":")).encode("utf-8")
    b64 = base64.urlsafe_b64encode(payload).decode("ascii")
    sig = hmac.new(SERVER_SECRET, b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{b64}.{sig}"


def verify_session(token: str) -> dict | None:
    if not token or "." not in token:
        return None
    b64, sig = token.split(".", 1)
    expected = hmac.new(SERVER_SECRET, b64.encode("ascii"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected):
        return None
    try:
        data = json.loads(base64.urlsafe_b64decode(b64.encode("ascii")).decode("utf-8"))
        if data.get("exp", 0) < int(datetime.now(timezone.utc).timestamp()):
            return None
        return data
    except Exception:
        return None


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(force_reset: bool = False) -> None:
    if force_reset and os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    first_init = not os.path.exists(DB_PATH)
    conn = get_db()
    if not first_init:
        conn.close()
        return

    conn.executescript("""
    CREATE TABLE Roles (
        RoleId INTEGER PRIMARY KEY AUTOINCREMENT,
        RoleName TEXT NOT NULL UNIQUE,
        Description TEXT NOT NULL,
        HierarchyLevel INTEGER NOT NULL CHECK (HierarchyLevel BETWEEN 1 AND 5)
    );
    CREATE TABLE Departments (
        DepartmentId INTEGER PRIMARY KEY AUTOINCREMENT,
        DepartmentCode TEXT NOT NULL UNIQUE,
        DepartmentName TEXT NOT NULL UNIQUE,
        CostCenter TEXT NOT NULL,
        IsActive INTEGER NOT NULL DEFAULT 1
    );
    CREATE TABLE Users (
        UserId INTEGER PRIMARY KEY AUTOINCREMENT,
        Username TEXT NOT NULL UNIQUE,
        Email TEXT NOT NULL UNIQUE,
        PasswordHash TEXT NOT NULL,
        PasswordSalt TEXT NOT NULL,
        RoleId INTEGER NOT NULL REFERENCES Roles(RoleId),
        IsActive INTEGER NOT NULL DEFAULT 1,
        LastLoginAt TEXT,
        CreatedAt TEXT NOT NULL DEFAULT (datetime('now'))
    );
    CREATE TABLE Employees (
        EmployeeId INTEGER PRIMARY KEY AUTOINCREMENT,
        UserId INTEGER NOT NULL UNIQUE REFERENCES Users(UserId),
        EmployeeCode TEXT NOT NULL UNIQUE,
        FirstName TEXT NOT NULL,
        LastName TEXT NOT NULL,
        Phone TEXT NOT NULL,
        JobTitle TEXT NOT NULL,
        DepartmentId INTEGER NOT NULL REFERENCES Departments(DepartmentId),
        ManagerId INTEGER REFERENCES Employees(EmployeeId),
        HireDate TEXT NOT NULL,
        Salary REAL NOT NULL CHECK (Salary >= 0),
        EmploymentStatus TEXT NOT NULL DEFAULT 'Active' CHECK (EmploymentStatus IN ('Active', 'OnLeave', 'Terminated')),
        UpdatedAt TEXT NOT NULL DEFAULT (datetime('now'))
    );
    CREATE TABLE EmployeeAddresses (
        AddressId INTEGER PRIMARY KEY AUTOINCREMENT,
        EmployeeId INTEGER NOT NULL REFERENCES Employees(EmployeeId) ON DELETE CASCADE,
        AddressType TEXT NOT NULL CHECK (AddressType IN ('Primary', 'Mailing')),
        Street TEXT NOT NULL,
        City TEXT NOT NULL,
        StateCode TEXT NOT NULL,
        PostalCode TEXT NOT NULL,
        Country TEXT NOT NULL DEFAULT 'USA',
        UNIQUE (EmployeeId, AddressType)
    );
    CREATE TABLE ApprovalRequests (
        RequestId INTEGER PRIMARY KEY AUTOINCREMENT,
        EmployeeId INTEGER NOT NULL REFERENCES Employees(EmployeeId),
        RequestType TEXT NOT NULL CHECK (RequestType IN ('Leave', 'ProfileChange', 'Promotion', 'Onboarding')),
        Title TEXT NOT NULL,
        Details TEXT NOT NULL,
        CurrentStage TEXT NOT NULL DEFAULT 'PendingManager' CHECK (CurrentStage IN ('PendingManager', 'PendingHR', 'Completed')),
        Status TEXT NOT NULL DEFAULT 'Pending' CHECK (Status IN ('Pending', 'Approved', 'Rejected', 'Cancelled')),
        CreatedAt TEXT NOT NULL DEFAULT (datetime('now')),
        UpdatedAt TEXT NOT NULL DEFAULT (datetime('now'))
    );
    CREATE TABLE ApprovalActions (
        ActionId INTEGER PRIMARY KEY AUTOINCREMENT,
        RequestId INTEGER NOT NULL REFERENCES ApprovalRequests(RequestId) ON DELETE CASCADE,
        ActorUserId INTEGER NOT NULL REFERENCES Users(UserId),
        Stage TEXT NOT NULL,
        Decision TEXT NOT NULL CHECK (Decision IN ('Submitted', 'Approved', 'Rejected', 'Cancelled')),
        Remarks TEXT,
        ActionAt TEXT NOT NULL DEFAULT (datetime('now'))
    );
    """)

    conn.executemany(
        "INSERT INTO Roles (RoleName, Description, HierarchyLevel) VALUES (?, ?, ?)",
        [
            ("SuperAdmin", "Full platform control: role management, departments, employee records, and override approvals.", 5),
            ("HRAdmin", "Human Resources administrator: employee onboarding/editing and Stage 2 final HR approvals.", 4),
            ("Manager", "Department manager: manages direct reports and executes Stage 1 approvals.", 3),
            ("TeamLead", "Team lead: views department roster and recommends team submissions.", 2),
            ("Employee", "Standard employee: manages own profile requests and submits leave/change requests.", 1),
        ],
    )
    conn.executemany(
        "INSERT INTO Departments (DepartmentCode, DepartmentName, CostCenter) VALUES (?, ?, ?)",
        [
            ("ENG", "Engineering", "CC-100"),
            ("HR", "Human Resources", "CC-200"),
            ("FIN", "Finance & Payroll", "CC-300"),
            ("OPS", "Operations", "CC-400"),
        ],
    )

    demo_pw_hash, demo_pw_salt = hash_password("Portal@123")
    conn.executemany(
        "INSERT INTO Users (Username, Email, PasswordHash, PasswordSalt, RoleId) VALUES (?, ?, ?, ?, ?)",
        [
            ("superadmin", "superadmin@empportal.local", demo_pw_hash, demo_pw_salt, 1),
            ("hradmin", "hr.admin@empportal.local", demo_pw_hash, demo_pw_salt, 2),
            ("manager", "elena.mgr@empportal.local", demo_pw_hash, demo_pw_salt, 3),
            ("teamlead", "marcus.tl@empportal.local", demo_pw_hash, demo_pw_salt, 4),
            ("employee", "priya.dev@empportal.local", demo_pw_hash, demo_pw_salt, 5),
            ("alex.eng", "alex.eng@empportal.local", demo_pw_hash, demo_pw_salt, 5),
        ],
    )

    conn.executemany(
        """INSERT INTO Employees
           (UserId, EmployeeCode, FirstName, LastName, Phone, JobTitle, DepartmentId, ManagerId, HireDate, Salary, EmploymentStatus)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        [
            (1, "EMP-1001", "Vikram", "Rao", "+1-555-0101", "VP of Platform", 1, None, "2020-01-15", 165000.00, "Active"),
            (2, "EMP-1002", "Sarah", "Jenkins", "+1-555-0102", "HR Director", 2, 1, "2021-03-01", 122000.00, "Active"),
            (3, "EMP-1003", "Elena", "Vance", "+1-555-0103", "Engineering Manager", 1, 1, "2021-07-12", 138000.00, "Active"),
            (4, "EMP-1004", "Marcus", "Chen", "+1-555-0104", "Senior Team Lead", 1, 3, "2022-02-14", 115000.00, "Active"),
            (5, "EMP-1005", "Priya", "Nair", "+1-555-0105", "Software Engineer II", 1, 3, "2023-06-05", 96000.00, "Active"),
            (6, "EMP-1006", "Alex", "Rivera", "+1-555-0106", "QA Automation Analyst", 1, 3, "2024-01-22", 84000.00, "Active"),
        ],
    )

    conn.executemany(
        "INSERT INTO EmployeeAddresses (EmployeeId, AddressType, Street, City, StateCode, PostalCode, Country) VALUES (?, 'Primary', ?, ?, ?, ?, 'USA')",
        [
            (1, "100 Executive Way", "Seattle", "WA", "98101"),
            (2, "240 People Plaza", "Seattle", "WA", "98102"),
            (3, "415 Pine St", "Bellevue", "WA", "98004"),
            (4, "88 Cedar Ave", "Redmond", "WA", "98052"),
            (5, "712 Lakeview Blvd", "Seattle", "WA", "98109"),
            (6, "319 Harbor Dr", "Kirkland", "WA", "98033"),
        ],
    )

    conn.executemany(
        "INSERT INTO ApprovalRequests (EmployeeId, RequestType, Title, Details, CurrentStage, Status) VALUES (?, ?, ?, ?, ?, ?)",
        [
            (5, "Leave", "Annual Leave - Dec 22 to Dec 26", "Family holiday travel; handoff covered by Alex Rivera.", "PendingManager", "Pending"),
            (4, "ProfileChange", "Update Primary Phone & Street", "Relocated to Kirkland apartment.", "PendingHR", "Pending"),
            (6, "Promotion", "Promotion to Senior QA Engineer", "Completed Q3 automation suite milestone.", "Completed", "Approved"),
        ],
    )

    conn.executemany(
        "INSERT INTO ApprovalActions (RequestId, ActorUserId, Stage, Decision, Remarks) VALUES (?, ?, ?, ?, ?)",
        [
            (1, 5, "Submitted", "Submitted", "Submitted leave request for year-end."),
            (2, 4, "Submitted", "Submitted", "Requested address & phone update."),
            (2, 3, "PendingManager", "Approved", "Verified relocation details; forwarding to HR."),
            (3, 3, "Submitted", "Submitted", "Manager nominated Alex for promotion."),
            (3, 3, "PendingManager", "Approved", "Stage 1 manager sign-off complete."),
            (3, 2, "PendingHR", "Approved", "Stage 2 HR compensation band approved."),
        ],
    )
    conn.commit()
    conn.close()


def esc(val) -> str:
    return html.escape("" if val is None else str(val))


def render_layout(title: str, body: str, session: dict | None, flash_success: str = "", flash_error: str = "") -> str:
    role = session["role"] if session else ""
    csrf = session["csrf"] if session else "anon-csrf"
    nav_links = ""
    if session:
        role_link = '<li class="nav-item"><a class="nav-link" href="/Roles/Index">Role Access</a></li>' if role == "SuperAdmin" else ""
        nav_links = f"""
        <button class="navbar-toggler" type="button" data-bs-toggle="collapse" data-bs-target="#portalNavbar" aria-label="Toggle navigation">
            <span class="navbar-toggler-icon"></span>
        </button>
        <div class="collapse navbar-collapse" id="portalNavbar">
            <ul class="navbar-nav me-auto mb-2 mb-lg-0">
                <li class="nav-item"><a class="nav-link" href="/Dashboard/Index">Dashboard</a></li>
                <li class="nav-item"><a class="nav-link" href="/Employees/Index">Employees</a></li>
                <li class="nav-item"><a class="nav-link" href="/Approvals/Index">Approvals</a></li>
                {role_link}
            </ul>
            <div class="d-flex flex-column flex-lg-row align-items-start align-items-lg-center gap-2 gap-lg-3">
                <span class="text-white-50 small">Signed in as <strong class="text-white">{esc(session['name'])}</strong></span>
                <span class="role-pill role-{esc(role)}">{esc(role)}</span>
                <form action="/Account/Logout" method="post" class="d-inline">
                    <input type="hidden" name="__RequestVerificationToken" value="{esc(csrf)}" />
                    <button type="submit" class="btn btn-sm btn-outline-light btn-touch">Sign Out</button>
                </form>
            </div>
        </div>"""

    alerts = ""
    if flash_success:
        alerts += f'<div class="alert alert-success alert-dismissible fade show" role="alert">{esc(flash_success)}<button type="button" class="btn-close" data-bs-dismiss="alert"></button></div>'
    if flash_error:
        alerts += f'<div class="alert alert-danger alert-dismissible fade show" role="alert">{esc(flash_error)}<button type="button" class="btn-close" data-bs-dismiss="alert"></button></div>'

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>{esc(title)} - Employee Management Portal</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css" rel="stylesheet" />
    <link href="/Content/portal.css" rel="stylesheet" />
</head>
<body class="d-flex flex-column min-vh-100">
    <nav class="navbar navbar-expand-lg navbar-dark portal-navbar sticky-top">
        <div class="container-fluid px-3 px-lg-4">
            <a class="navbar-brand fw-bold d-flex align-items-center gap-2" href="/Dashboard/Index">
                <span class="badge bg-primary">EMP</span>
                <span>Employee Portal</span>
            </a>
            {nav_links}
        </div>
    </nav>
    <main class="container-fluid px-3 px-lg-4 py-4 flex-grow-1">
        <div id="portal-toast-container"></div>
        {alerts}
        {body}
    </main>
    <footer class="bg-white border-top py-3 mt-auto">
        <div class="container-fluid px-3 px-lg-4 d-flex flex-column flex-sm-row justify-content-between text-muted small">
            <span>Employee Management Portal &bull; Local Preview (Mirrors ASP.NET MVC 5 + SQL Server 3NF Schema)</span>
            <span>5-Role RBAC &amp; Multi-Stage Approval Engine</span>
        </div>
    </footer>
    <script src="https://code.jquery.com/jquery-3.7.1.min.js"></script>
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js"></script>
    <script src="/Scripts/portal.js"></script>
</body>
</html>"""


class PortalHandler(http.server.BaseHTTPRequestHandler):
    server_version = "EmployeePortalPreview/1.0"

    def log_message(self, format, *args):
        pass

    def _current_session(self) -> dict | None:
        raw_cookie = self.headers.get("Cookie", "")
        jar = http.cookies.SimpleCookie()
        try:
            jar.load(raw_cookie)
        except Exception:
            return None
        if COOKIE_NAME not in jar:
            return None
        return verify_session(jar[COOKIE_NAME].value)

    def _is_ajax(self) -> bool:
        return self.headers.get("X-Requested-With", "").lower() == "xmlhttprequest"

    def _send_html(self, status: int, body: str, extra_headers: list[tuple[str, str]] | None = None):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        if extra_headers:
            for k, v in extra_headers:
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _send_json(self, status: int, obj: dict):
        data = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _redirect(self, location: str, extra_headers: list[tuple[str, str]] | None = None):
        self.send_response(302)
        self.send_header("Location", location)
        if extra_headers:
            for k, v in extra_headers:
                self.send_header(k, v)
        self.end_headers()

    def _read_form(self) -> dict[str, str]:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8", errors="replace")
        parsed = urllib.parse.parse_qs(raw, keep_blank_values=True)
        return {k: v[0] if v else "" for k, v in parsed.items()}

    def _require_auth(self, allowed_roles: set[str] | None = None) -> dict | None:
        session = self._current_session()
        if not session:
            if self._is_ajax():
                self._send_json(401, {"success": False, "message": "Authentication required."})
            else:
                self._redirect("/Account/Login")
            return None
        if allowed_roles and session["role"] not in allowed_roles:
            if self._is_ajax():
                self._send_json(403, {"success": False, "message": "Access denied for your role."})
            else:
                self._redirect("/Account/AccessDenied")
            return None
        return session

    def _verify_csrf(self, session: dict, form: dict[str, str]) -> bool:
        return hmac.compare_digest(form.get("__RequestVerificationToken", ""), session.get("csrf", ""))

    def _query_scoped_employees(self, conn: sqlite3.Connection, caller_uid: int, caller_role: str, dept_id: str, search: str):
        caller = conn.execute("SELECT EmployeeId, DepartmentId FROM Employees WHERE UserId = ?", (caller_uid,)).fetchone()
        caller_emp_id = caller["EmployeeId"] if caller else 0
        caller_dept_id = caller["DepartmentId"] if caller else 0

        sql = """
        SELECT e.EmployeeId, e.UserId, e.EmployeeCode, e.FirstName, e.LastName, u.Username, u.Email,
               r.RoleName, e.Phone, e.JobTitle, e.DepartmentId, d.DepartmentCode, d.DepartmentName,
               e.ManagerId, e.HireDate, e.Salary, e.EmploymentStatus, u.IsActive
        FROM Employees e
        JOIN Users u ON u.UserId = e.UserId
        JOIN Roles r ON r.RoleId = u.RoleId
        JOIN Departments d ON d.DepartmentId = e.DepartmentId
        WHERE 1=1
        """
        params: list = []
        if dept_id and dept_id.isdigit():
            sql += " AND e.DepartmentId = ?"
            params.append(int(dept_id))
        if search:
            like = f"%{search}%"
            sql += " AND (e.EmployeeCode LIKE ? OR e.FirstName LIKE ? OR e.LastName LIKE ? OR u.Email LIKE ? OR e.JobTitle LIKE ?)"
            params.extend([like, like, like, like, like])

        if caller_role in ("SuperAdmin", "HRAdmin"):
            pass
        elif caller_role == "Manager":
            sql += " AND (e.ManagerId = ? OR e.EmployeeId = ?)"
            params.extend([caller_emp_id, caller_emp_id])
        elif caller_role == "TeamLead":
            sql += " AND e.DepartmentId = ?"
            params.append(caller_dept_id)
        else:
            sql += " AND e.UserId = ?"
            params.append(caller_uid)

        sql += " ORDER BY e.EmployeeCode ASC"
        return [dict(row) for row in conn.execute(sql, params).fetchall()]

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)
        flash_ok = qs.get("ok", [""])[0]
        flash_err = qs.get("err", [""])[0]

        if path == "/Content/portal.css":
            return self._serve_static(os.path.join(CONTENT_DIR, "portal.css"), "text/css; charset=utf-8")
        if path == "/Scripts/portal.js":
            return self._serve_static(os.path.join(SCRIPTS_DIR, "portal.js"), "application/javascript; charset=utf-8")

        if path == "/Account/Login":
            session = self._current_session()
            if session:
                return self._redirect("/Dashboard/Index")
            return self._render_login(flash_err)

        if path == "/Account/AccessDenied":
            session = self._current_session()
            body = """
            <div class="row justify-content-center py-5"><div class="col-12 col-md-7 col-lg-5">
            <div class="portal-card p-4 text-center">
                <span class="badge bg-danger-subtle text-danger mb-2 px-3 py-2">HTTP 403 Forbidden</span>
                <h1 class="h4 fw-bold">Role Authorization Required</h1>
                <p class="text-muted">Your current role does not have permission to access this resource or workflow action.</p>
                <a href="/Dashboard/Index" class="btn btn-primary btn-touch">Return to Dashboard</a>
            </div></div></div>"""
            return self._send_html(403, render_layout("Access Denied", body, session))

        if path in ("/", "/Dashboard", "/Dashboard/Index"):
            session = self._require_auth()
            if not session:
                return
            return self._render_dashboard(session, flash_ok, flash_err)

        if path in ("/Employees", "/Employees/Index"):
            session = self._require_auth()
            if not session:
                return
            dept_id = qs.get("departmentId", [""])[0]
            search = qs.get("search", [""])[0].strip()
            conn = get_db()
            rows = self._query_scoped_employees(conn, session["uid"], session["role"], dept_id, search)
            if self._is_ajax():
                conn.close()
                return self._send_json(200, {"success": True, "employees": rows})
            depts = [dict(r) for r in conn.execute("SELECT * FROM Departments WHERE IsActive = 1 ORDER BY DepartmentName").fetchall()]
            conn.close()
            return self._render_employees(session, rows, depts, dept_id, search, flash_ok, flash_err)

        if path == "/Employees/Create":
            session = self._require_auth({"SuperAdmin", "HRAdmin"})
            if not session:
                return
            return self._render_employee_form(session, None, {})

        if path.startswith("/Employees/Edit/"):
            session = self._require_auth({"SuperAdmin", "HRAdmin"})
            if not session:
                return
            emp_id_str = path.rsplit("/", 1)[-1]
            if not emp_id_str.isdigit():
                return self._send_html(404, "Employee not found")
            return self._render_employee_form(session, int(emp_id_str), {})

        if path in ("/Approvals", "/Approvals/Index"):
            session = self._require_auth()
            if not session:
                return
            return self._render_approvals(session, flash_ok, flash_err)

        if path in ("/Roles", "/Roles/Index"):
            session = self._require_auth({"SuperAdmin"})
            if not session:
                return
            return self._render_roles(session, flash_ok, flash_err)

        self._send_html(404, render_layout("Not Found", "<div class='portal-card p-4'><h5>404 - Page Not Found</h5></div>", self._current_session()))

    def do_POST(self):
        path = urllib.parse.urlparse(self.path).path
        form = self._read_form()

        if path == "/Account/Login":
            identifier = form.get("UsernameOrEmail", "").strip()
            password = form.get("Password", "")
            conn = get_db()
            user = conn.execute("""
                SELECT u.*, r.RoleName, e.FirstName, e.LastName
                FROM Users u
                JOIN Roles r ON r.RoleId = u.RoleId
                LEFT JOIN Employees e ON e.UserId = u.UserId
                WHERE u.Username = ? OR u.Email = ?
            """, (identifier, identifier)).fetchone()
            if not user or not user["IsActive"] or not verify_password(password, user["PasswordHash"], user["PasswordSalt"]):
                conn.close()
                return self._render_login("Invalid credentials or inactive account.")
            conn.execute("UPDATE Users SET LastLoginAt = datetime('now') WHERE UserId = ?", (user["UserId"],))
            conn.commit()
            conn.close()
            full_name = f"{user['FirstName']} {user['LastName']}" if user["FirstName"] else user["Username"]
            csrf = secrets.token_urlsafe(24)
            cookie_val = sign_session(user["UserId"], user["Username"], user["RoleName"], full_name, csrf)
            return self._redirect(
                "/Dashboard/Index",
                [("Set-Cookie", f"{COOKIE_NAME}={cookie_val}; Path=/; HttpOnly; SameSite=Lax")],
            )

        if path == "/Account/Logout":
            return self._redirect("/Account/Login", [("Set-Cookie", f"{COOKIE_NAME}=; Path=/; Max-Age=0; HttpOnly")])

        if path == "/Employees/Create" or path == "/Employees/Edit":
            session = self._require_auth({"SuperAdmin", "HRAdmin"})
            if not session:
                return
            if not self._verify_csrf(session, form):
                return self._send_html(403, "Invalid anti-forgery token.")
            return self._handle_employee_upsert(session, form, is_edit=(path == "/Employees/Edit"))

        if path == "/Approvals/Create":
            session = self._require_auth()
            if not session:
                return
            if not self._verify_csrf(session, form):
                return self._send_html(403, "Invalid anti-forgery token.")
            return self._handle_approval_create(session, form)

        if path == "/Approvals/Decide":
            session = self._require_auth()
            if not session:
                return
            if not self._verify_csrf(session, form):
                return self._send_json(403, {"success": False, "message": "Invalid anti-forgery token."}) if self._is_ajax() else self._send_html(403, "Invalid anti-forgery token.")
            return self._handle_approval_decide(session, form)

        if path == "/Roles/AssignRole":
            session = self._require_auth({"SuperAdmin"})
            if not session:
                return
            if not self._verify_csrf(session, form):
                return self._send_html(403, "Invalid anti-forgery token.")
            return self._handle_assign_role(session, form)

        self._send_html(404, "Not Found")

    def _serve_static(self, filepath: str, content_type: str):
        if not os.path.isfile(filepath):
            return self._send_html(404, "Asset not found")
        with open(filepath, "rb") as f:
            data = f.read()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _render_login(self, error_msg: str = ""):
        err_html = f'<div class="alert alert-danger py-2 small">{esc(error_msg)}</div>' if error_msg else ""
        body = f"""
        <div class="row justify-content-center py-4">
            <div class="col-12 col-sm-10 col-md-7 col-lg-5 col-xl-4">
                <div class="portal-card p-4 p-md-5">
                    <h1 class="h4 fw-bold mb-1">Portal Sign In</h1>
                    <p class="text-muted small mb-4">Forms-authenticated access across 5 enterprise roles.</p>
                    {err_html}
                    <form action="/Account/Login" method="post" class="needs-validation" novalidate>
                        <div class="mb-3">
                            <label class="form-label fw-semibold" for="UsernameOrEmail">Username or Email</label>
                            <input id="UsernameOrEmail" name="UsernameOrEmail" class="form-control" required placeholder="superadmin, hradmin, manager, teamlead, employee" />
                        </div>
                        <div class="mb-3">
                            <label class="form-label fw-semibold" for="Password">Password</label>
                            <input id="Password" name="Password" type="password" class="form-control" required placeholder="Enter password" />
                        </div>
                        <button type="submit" class="btn btn-primary w-100 btn-touch fw-semibold">Sign In</button>
                    </form>
                    <hr class="my-4" />
                    <div class="small text-muted">
                        <div class="fw-semibold mb-2">Demo Accounts (Password: <code>Portal@123</code>)</div>
                        <div class="d-flex flex-wrap gap-1">
                            <button type="button" class="btn btn-sm btn-outline-secondary js-quick-login" data-user="superadmin">SuperAdmin</button>
                            <button type="button" class="btn btn-sm btn-outline-secondary js-quick-login" data-user="hradmin">HRAdmin</button>
                            <button type="button" class="btn btn-sm btn-outline-secondary js-quick-login" data-user="manager">Manager</button>
                            <button type="button" class="btn btn-sm btn-outline-secondary js-quick-login" data-user="teamlead">TeamLead</button>
                            <button type="button" class="btn btn-sm btn-outline-secondary js-quick-login" data-user="employee">Employee</button>
                        </div>
                    </div>
                </div>
            </div>
        </div>
        <script>
            document.querySelectorAll('.js-quick-login').forEach(function(btn) {{
                btn.addEventListener('click', function() {{
                    document.getElementById('UsernameOrEmail').value = btn.dataset.user;
                    document.getElementById('Password').value = 'Portal@123';
                }});
            }});
        </script>"""
        self._send_html(200, render_layout("Sign In", body, None))

    def _render_dashboard(self, session: dict, flash_ok: str, flash_err: str):
        conn = get_db()
        caller_emp = conn.execute("SELECT EmployeeId, DepartmentId FROM Employees WHERE UserId = ?", (session["uid"],)).fetchone()
        caller_emp_id = caller_emp["EmployeeId"] if caller_emp else 0
        caller_dept_id = caller_emp["DepartmentId"] if caller_emp else 0

        active_emp = conn.execute("SELECT COUNT(*) FROM Employees WHERE EmploymentStatus = 'Active'").fetchone()[0]
        active_dept = conn.execute("SELECT COUNT(*) FROM Departments WHERE IsActive = 1").fetchone()[0]
        my_pending = conn.execute("SELECT COUNT(*) FROM ApprovalRequests WHERE EmployeeId = ? AND Status = 'Pending'", (caller_emp_id,)).fetchone()[0]

        role = session["role"]
        if role == "SuperAdmin":
            actionable = conn.execute("SELECT COUNT(*) FROM ApprovalRequests WHERE Status = 'Pending'").fetchone()[0]
        elif role == "Manager":
            actionable = conn.execute("""
                SELECT COUNT(*) FROM ApprovalRequests ar JOIN Employees e ON e.EmployeeId = ar.EmployeeId
                WHERE ar.Status = 'Pending' AND ar.CurrentStage = 'PendingManager' AND e.ManagerId = ?
            """, (caller_emp_id,)).fetchone()[0]
        elif role == "HRAdmin":
            actionable = conn.execute("SELECT COUNT(*) FROM ApprovalRequests WHERE Status = 'Pending' AND CurrentStage = 'PendingHR'").fetchone()[0]
        else:
            actionable = 0

        req_sql = """
            SELECT ar.*, e.FirstName, e.LastName
            FROM ApprovalRequests ar
            JOIN Employees e ON e.EmployeeId = ar.EmployeeId
            WHERE 1=1
        """
        req_params: list = []
        if role == "Manager":
            req_sql += " AND (e.ManagerId = ? OR ar.EmployeeId = ?)"
            req_params.extend([caller_emp_id, caller_emp_id])
        elif role == "TeamLead":
            req_sql += " AND e.DepartmentId = ?"
            req_params.append(caller_dept_id)
        elif role == "Employee":
            req_sql += " AND e.UserId = ?"
            req_params.append(session["uid"])
        req_sql += " ORDER BY ar.RequestId DESC LIMIT 8"
        recent = conn.execute(req_sql, req_params).fetchall()
        conn.close()

        rows_html = "".join(f"""
            <tr>
                <td data-label="ID">#{r['RequestId']}</td>
                <td data-label="Employee">{esc(r['FirstName'])} {esc(r['LastName'])}</td>
                <td data-label="Type">{esc(r['RequestType'])}</td>
                <td data-label="Title">{esc(r['Title'])}</td>
                <td data-label="Stage"><span class="badge bg-light text-dark border">{esc(r['CurrentStage'])}</span></td>
                <td data-label="Status"><span class="badge bg-primary-subtle text-primary">{esc(r['Status'])}</span></td>
            </tr>""" for r in recent)

        body = f"""
        <div class="d-flex flex-column flex-md-row justify-content-between align-items-md-center gap-2 mb-4">
            <div>
                <h1 class="h3 fw-bold mb-1">Welcome, {esc(session['name'])}</h1>
                <p class="text-muted mb-0">Role scope: <span class="role-pill role-{esc(role)}">{esc(role)}</span></p>
            </div>
            <div class="d-flex gap-2">
                <a href="/Approvals/Index" class="btn btn-primary btn-touch">Approval Queue</a>
                <a href="/Employees/Index" class="btn btn-outline-secondary btn-touch">Employee Directory</a>
            </div>
        </div>
        <div class="row g-3 mb-4">
            <div class="col-6 col-lg-3"><div class="portal-card kpi-card p-3 h-100"><div class="text-muted small">Active Employees</div><div class="kpi-value mt-1">{active_emp}</div></div></div>
            <div class="col-6 col-lg-3"><div class="portal-card kpi-card p-3 h-100"><div class="text-muted small">Departments</div><div class="kpi-value mt-1">{active_dept}</div></div></div>
            <div class="col-6 col-lg-3"><div class="portal-card kpi-card p-3 h-100"><div class="text-muted small">Actionable Approvals</div><div class="kpi-value mt-1">{actionable}</div></div></div>
            <div class="col-6 col-lg-3"><div class="portal-card kpi-card p-3 h-100"><div class="text-muted small">My Pending Requests</div><div class="kpi-value mt-1">{my_pending}</div></div></div>
        </div>
        <div class="portal-card p-3 p-md-4">
            <div class="d-flex justify-content-between align-items-center mb-3">
                <h2 class="h5 fw-bold mb-0">Recent Workflow Activity</h2>
                <a href="/Approvals/Index" class="small text-decoration-none">View all &rarr;</a>
            </div>
            <div class="table-responsive">
                <table class="table align-middle mobile-stack-table mb-0">
                    <thead><tr><th>ID</th><th>Employee</th><th>Type</th><th>Title</th><th>Stage</th><th>Status</th></tr></thead>
                    <tbody>{rows_html}</tbody>
                </table>
            </div>
        </div>"""
        self._send_html(200, render_layout("Dashboard", body, session, flash_ok, flash_err))

    def _render_employees(self, session: dict, rows: list[dict], depts: list[dict], selected_dept: str, search: str, flash_ok: str, flash_err: str):
        can_edit = session["role"] in ("SuperAdmin", "HRAdmin")
        add_btn = '<a href="/Employees/Create" class="btn btn-primary btn-touch">+ Add Employee</a>' if can_edit else ""
        dept_opts = "".join(
            f'<option value="{d["DepartmentId"]}" {"selected" if str(d["DepartmentId"]) == selected_dept else ""}>{esc(d["DepartmentName"])} ({esc(d["DepartmentCode"])})</option>'
            for d in depts
        )
        trs = ""
        for e in rows:
            action = f'<a href="/Employees/Edit/{e["EmployeeId"]}" class="btn btn-sm btn-outline-primary btn-touch">Edit</a>' if can_edit else '<span class="text-muted small">Read-only</span>'
            trs += f"""
            <tr>
                <td data-label="Code" class="fw-semibold">{esc(e['EmployeeCode'])}</td>
                <td data-label="Employee"><div>{esc(e['FirstName'])} {esc(e['LastName'])}</div><div class="small text-muted">{esc(e['Email'])}</div></td>
                <td data-label="Title">{esc(e['JobTitle'])}</td>
                <td data-label="Department">{esc(e['DepartmentName'])}</td>
                <td data-label="Role"><span class="role-pill role-{esc(e['RoleName'])}">{esc(e['RoleName'])}</span></td>
                <td data-label="Status"><span class="badge bg-success-subtle text-success">{esc(e['EmploymentStatus'])}</span></td>
                <td data-label="Action" class="text-md-end">{action}</td>
            </tr>"""

        body = f"""
        <div class="d-flex flex-column flex-md-row justify-content-between align-items-md-center gap-2 mb-4">
            <div>
                <h1 class="h3 fw-bold mb-1">Employee Directory</h1>
                <p class="text-muted mb-0">Scoped automatically by role permissions (<code>{esc(session['role'])}</code>).</p>
            </div>
            {add_btn}
        </div>
        <div class="portal-card p-3 p-md-4 mb-4">
            <div class="row g-2">
                <div class="col-12 col-md-7">
                    <label for="filter-search" class="form-label small fw-semibold">Search</label>
                    <input id="filter-search" type="search" class="form-control" placeholder="Search name, code, email, or title..." value="{esc(search)}" />
                </div>
                <div class="col-12 col-md-5">
                    <label for="filter-department" class="form-label small fw-semibold">Department</label>
                    <select id="filter-department" class="form-select"><option value="">All Departments</option>{dept_opts}</select>
                </div>
            </div>
        </div>
        <div class="portal-card p-3 p-md-4">
            <div class="table-responsive">
                <table class="table align-middle mobile-stack-table mb-0">
                    <thead><tr><th>Code</th><th>Employee</th><th>Job Title</th><th>Department</th><th>Role</th><th>Status</th><th class="text-end">Action</th></tr></thead>
                    <tbody id="employee-table-body" data-endpoint="/Employees/Index" data-can-edit="{'true' if can_edit else 'false'}">{trs}</tbody>
                </table>
            </div>
        </div>"""
        self._send_html(200, render_layout("Employees", body, session, flash_ok, flash_err))

    def _render_employee_form(self, session: dict, emp_id: int | None, form_data: dict, errors: list[str] | None = None):
        conn = get_db()
        roles = conn.execute("SELECT * FROM Roles ORDER BY HierarchyLevel DESC").fetchall()
        depts = conn.execute("SELECT * FROM Departments WHERE IsActive = 1 ORDER BY DepartmentName").fetchall()
        mgrs = conn.execute("SELECT EmployeeId, FirstName, LastName FROM Employees WHERE (? IS NULL OR EmployeeId != ?) ORDER BY FirstName", (emp_id, emp_id)).fetchall()

        data = dict(form_data)
        if emp_id and not form_data:
            row = conn.execute("""
                SELECT e.*, u.Username, u.Email, u.RoleId, a.Street, a.City, a.StateCode, a.PostalCode
                FROM Employees e
                JOIN Users u ON u.UserId = e.UserId
                LEFT JOIN EmployeeAddresses a ON a.EmployeeId = e.EmployeeId AND a.AddressType = 'Primary'
                WHERE e.EmployeeId = ?
            """, (emp_id,)).fetchone()
            if not row:
                conn.close()
                return self._send_html(404, "Employee not found")
            data = {k: ("" if row[k] is None else str(row[k])) for k in row.keys()}
        conn.close()

        is_edit = bool(emp_id)
        err_box = ""
        if errors:
            err_box = '<div class="alert alert-danger"><ul class="mb-0">' + "".join(f"<li>{esc(e)}</li>" for e in errors) + "</ul></div>"

        role_opts = "".join(f'<option value="{r["RoleId"]}" {"selected" if str(r["RoleId"]) == data.get("RoleId", "") else ""}>{esc(r["RoleName"])}</option>' for r in roles)
        dept_opts = "".join(f'<option value="{d["DepartmentId"]}" {"selected" if str(d["DepartmentId"]) == data.get("DepartmentId", "") else ""}>{esc(d["DepartmentName"])}</option>' for d in depts)
        mgr_opts = '<option value="">-- None --</option>' + "".join(
            f'<option value="{m["EmployeeId"]}" {"selected" if str(m["EmployeeId"]) == data.get("ManagerId", "") else ""}>{esc(m["FirstName"])} {esc(m["LastName"])}</option>'
            for m in mgrs
        )
        pw_field = "" if is_edit else f"""
            <div class="col-12 col-md-4">
                <label class="form-label fw-semibold">Initial Password</label>
                <input name="InitialPassword" type="password" class="form-control" required minlength="8" />
            </div>"""

        body = f"""
        <div class="d-flex justify-content-between align-items-center mb-4">
            <h1 class="h3 fw-bold mb-0">{'Edit Employee' if is_edit else 'Create Employee'}</h1>
            <a href="/Employees/Index" class="btn btn-outline-secondary btn-touch">Back to Directory</a>
        </div>
        <div class="portal-card p-3 p-md-4">
            {err_box}
            <form action="{'/Employees/Edit' if is_edit else '/Employees/Create'}" method="post" class="needs-validation" novalidate>
                <input type="hidden" name="__RequestVerificationToken" value="{esc(session['csrf'])}" />
                <input type="hidden" name="EmployeeId" value="{esc(emp_id or '')}" />
                <div class="row g-3">
                    <div class="col-12 col-md-4"><label class="form-label fw-semibold">Employee Code</label><input name="EmployeeCode" class="form-control" required placeholder="EMP-1007" value="{esc(data.get('EmployeeCode', ''))}" /></div>
                    <div class="col-12 col-md-4"><label class="form-label fw-semibold">First Name</label><input name="FirstName" class="form-control" required value="{esc(data.get('FirstName', ''))}" /></div>
                    <div class="col-12 col-md-4"><label class="form-label fw-semibold">Last Name</label><input name="LastName" class="form-control" required value="{esc(data.get('LastName', ''))}" /></div>
                    <div class="col-12 col-md-4"><label class="form-label fw-semibold">Username</label><input name="Username" class="form-control" required {'readonly' if is_edit else ''} value="{esc(data.get('Username', ''))}" /></div>
                    <div class="col-12 col-md-4"><label class="form-label fw-semibold">Email</label><input name="Email" type="email" class="form-control" required value="{esc(data.get('Email', ''))}" /></div>
                    {pw_field}
                    <div class="col-12 col-md-4"><label class="form-label fw-semibold">Phone</label><input name="Phone" class="form-control" required value="{esc(data.get('Phone', ''))}" /></div>
                    <div class="col-12 col-md-4"><label class="form-label fw-semibold">Job Title</label><input name="JobTitle" class="form-control" required value="{esc(data.get('JobTitle', ''))}" /></div>
                    <div class="col-12 col-md-4"><label class="form-label fw-semibold">Role</label><select name="RoleId" class="form-select" required>{role_opts}</select></div>
                    <div class="col-12 col-md-4"><label class="form-label fw-semibold">Department</label><select name="DepartmentId" class="form-select" required>{dept_opts}</select></div>
                    <div class="col-12 col-md-4"><label class="form-label fw-semibold">Manager</label><select name="ManagerId" class="form-select">{mgr_opts}</select></div>
                    <div class="col-12 col-md-2"><label class="form-label fw-semibold">Hire Date</label><input name="HireDate" type="date" class="form-control" required value="{esc(data.get('HireDate', date.today().isoformat()))}" /></div>
                    <div class="col-12 col-md-2"><label class="form-label fw-semibold">Salary</label><input name="Salary" type="number" step="0.01" min="15000" max="1000000" class="form-control" required value="{esc(data.get('Salary', '75000'))}" /></div>
                    <div class="col-12"><hr class="my-2" /><h2 class="h6 fw-bold">Primary Address (3NF)</h2></div>
                    <div class="col-12 col-md-5"><label class="form-label fw-semibold">Street</label><input name="Street" class="form-control" required value="{esc(data.get('Street', ''))}" /></div>
                    <div class="col-12 col-md-3"><label class="form-label fw-semibold">City</label><input name="City" class="form-control" required value="{esc(data.get('City', ''))}" /></div>
                    <div class="col-6 col-md-2"><label class="form-label fw-semibold">State</label><input name="StateCode" class="form-control" required value="{esc(data.get('StateCode', ''))}" /></div>
                    <div class="col-6 col-md-2"><label class="form-label fw-semibold">Postal Code</label><input name="PostalCode" class="form-control" required value="{esc(data.get('PostalCode', ''))}" /></div>
                </div>
                <div class="mt-4 d-flex gap-2">
                    <button type="submit" class="btn btn-primary btn-touch px-4">Save Employee</button>
                    <a href="/Employees/Index" class="btn btn-outline-secondary btn-touch">Cancel</a>
                </div>
            </form>
        </div>"""
        self._send_html(200 if not errors else 400, render_layout("Employee Form", body, session))

    def _handle_employee_upsert(self, session: dict, form: dict[str, str], is_edit: bool):
        errors: list[str] = []
        emp_id = int(form["EmployeeId"]) if is_edit and form.get("EmployeeId", "").isdigit() else None
        code = form.get("EmployeeCode", "").strip().upper()
        first = form.get("FirstName", "").strip()
        last = form.get("LastName", "").strip()
        username = form.get("Username", "").strip()
        email = form.get("Email", "").strip()
        phone = form.get("Phone", "").strip()
        job = form.get("JobTitle", "").strip()
        role_id = form.get("RoleId", "")
        dept_id = form.get("DepartmentId", "")
        mgr_id = int(form["ManagerId"]) if form.get("ManagerId", "").isdigit() else None
        hire_date = form.get("HireDate", "").strip()
        street = form.get("Street", "").strip()
        city = form.get("City", "").strip()
        state = form.get("StateCode", "").strip().upper()
        postal = form.get("PostalCode", "").strip()
        pw = form.get("InitialPassword", "")

        if not re.match(r"^EMP-\d{4,6}$", code):
            errors.append("EmployeeCode must match EMP-XXXX format.")
        if len(first) < 2 or len(last) < 2:
            errors.append("FirstName and LastName must be at least 2 characters.")
        if not re.match(r"^[a-zA-Z0-9._-]{3,64}$", username):
            errors.append("Username must be 3-64 valid characters.")
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
            errors.append("Valid Email is required.")
        if not is_edit and len(pw) < 8:
            errors.append("InitialPassword must be at least 8 characters.")
        try:
            salary = float(form.get("Salary", "0"))
            if salary < 15000 or salary > 1000000:
                errors.append("Salary must be between 15,000 and 1,000,000.")
        except ValueError:
            salary = 0
            errors.append("Salary must be numeric.")
        if mgr_id and emp_id and mgr_id == emp_id:
            errors.append("An employee cannot be assigned as their own manager.")
        if not (phone and job and role_id.isdigit() and dept_id.isdigit() and hire_date and street and city and state and postal):
            errors.append("All required profile and address fields must be populated.")

        conn = get_db()
        if conn.execute("SELECT 1 FROM Employees WHERE EmployeeCode = ? AND (? IS NULL OR EmployeeId != ?)", (code, emp_id, emp_id)).fetchone():
            errors.append("EmployeeCode is already in use.")

        existing_uid = None
        if emp_id:
            r = conn.execute("SELECT UserId FROM Employees WHERE EmployeeId = ?", (emp_id,)).fetchone()
            existing_uid = r["UserId"] if r else None
        if conn.execute("SELECT 1 FROM Users WHERE Email = ? AND (? IS NULL OR UserId != ?)", (email, existing_uid, existing_uid)).fetchone():
            errors.append("Email address is already registered.")
        if not is_edit and conn.execute("SELECT 1 FROM Users WHERE Username = ?", (username,)).fetchone():
            errors.append("Username is already taken.")

        if errors:
            conn.close()
            return self._render_employee_form(session, emp_id, form, errors)

        if not is_edit:
            pw_hash, pw_salt = hash_password(pw)
            cur = conn.execute(
                "INSERT INTO Users (Username, Email, PasswordHash, PasswordSalt, RoleId) VALUES (?, ?, ?, ?, ?)",
                (username, email, pw_hash, pw_salt, int(role_id)),
            )
            new_uid = cur.lastrowid
            cur = conn.execute(
                """INSERT INTO Employees (UserId, EmployeeCode, FirstName, LastName, Phone, JobTitle, DepartmentId, ManagerId, HireDate, Salary, EmploymentStatus)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Active')""",
                (new_uid, code, first, last, phone, job, int(dept_id), mgr_id, hire_date, salary),
            )
            new_emp_id = cur.lastrowid
            conn.execute(
                "INSERT INTO EmployeeAddresses (EmployeeId, AddressType, Street, City, StateCode, PostalCode) VALUES (?, 'Primary', ?, ?, ?, ?)",
                (new_emp_id, street, city, state, postal),
            )
            msg = f"Employee {first} {last} created."
        else:
            conn.execute("UPDATE Users SET Email = ?, RoleId = ? WHERE UserId = ?", (email, int(role_id), existing_uid))
            conn.execute(
                """UPDATE Employees SET EmployeeCode=?, FirstName=?, LastName=?, Phone=?, JobTitle=?,
                   DepartmentId=?, ManagerId=?, HireDate=?, Salary=?, UpdatedAt=datetime('now') WHERE EmployeeId=?""",
                (code, first, last, phone, job, int(dept_id), mgr_id, hire_date, salary, emp_id),
            )
            conn.execute(
                """INSERT INTO EmployeeAddresses (EmployeeId, AddressType, Street, City, StateCode, PostalCode)
                   VALUES (?, 'Primary', ?, ?, ?, ?)
                   ON CONFLICT(EmployeeId, AddressType) DO UPDATE SET Street=excluded.Street, City=excluded.City, StateCode=excluded.StateCode, PostalCode=excluded.PostalCode""",
                (emp_id, street, city, state, postal),
            )
            msg = f"Employee {first} {last} updated."

        conn.commit()
        conn.close()
        self._redirect("/Employees/Index?ok=" + urllib.parse.quote(msg))

    def _render_approvals(self, session: dict, flash_ok: str, flash_err: str):
        conn = get_db()
        caller = conn.execute("SELECT EmployeeId, DepartmentId FROM Employees WHERE UserId = ?", (session["uid"],)).fetchone()
        caller_emp_id = caller["EmployeeId"] if caller else 0
        caller_dept_id = caller["DepartmentId"] if caller else 0
        role = session["role"]

        sql = """
            SELECT ar.*, e.FirstName, e.LastName, e.UserId AS OwnerUserId, d.DepartmentName
            FROM ApprovalRequests ar
            JOIN Employees e ON e.EmployeeId = ar.EmployeeId
            JOIN Departments d ON d.DepartmentId = e.DepartmentId
            WHERE 1=1
        """
        params: list = []
        if role == "Manager":
            sql += " AND (e.ManagerId = ? OR ar.EmployeeId = ?)"
            params.extend([caller_emp_id, caller_emp_id])
        elif role == "TeamLead":
            sql += " AND e.DepartmentId = ?"
            params.append(caller_dept_id)
        elif role == "Employee":
            sql += " AND e.UserId = ?"
            params.append(session["uid"])
        sql += " ORDER BY ar.RequestId DESC"
        requests = conn.execute(sql, params).fetchall()

        cards = ""
        for req in requests:
            actions = conn.execute("""
                SELECT aa.*, u.Username FROM ApprovalActions aa
                JOIN Users u ON u.UserId = aa.ActorUserId
                WHERE aa.RequestId = ? ORDER BY aa.ActionId ASC
            """, (req["RequestId"],)).fetchall()
            timeline = "".join(
                f'<div class="workflow-timeline-item"><strong>{esc(a["Decision"])}</strong> at <em>{esc(a["Stage"])}</em> by {esc(a["Username"])} &mdash; {esc(a["Remarks"])}</div>'
                for a in actions
            )

            can_mgr = req["Status"] == "Pending" and req["CurrentStage"] == "PendingManager" and role in ("Manager", "SuperAdmin")
            can_hr = req["Status"] == "Pending" and req["CurrentStage"] == "PendingHR" and role in ("HRAdmin", "SuperAdmin")
            can_cancel = req["Status"] == "Pending" and (req["OwnerUserId"] == session["uid"] or role == "SuperAdmin")

            btns = ""
            if can_mgr or can_hr:
                stage_lbl = "Stage 1" if can_mgr else "Stage 2 HR"
                btns += f"""
                <button type="button" class="btn btn-sm btn-success btn-touch js-open-decision" data-request-id="{req['RequestId']}" data-decision="Approved" data-title="{esc(req['Title'])}">Approve ({stage_lbl})</button>
                <button type="button" class="btn btn-sm btn-danger btn-touch js-open-decision" data-request-id="{req['RequestId']}" data-decision="Rejected" data-title="{esc(req['Title'])}">Reject</button>"""
            if can_cancel:
                rid = req["RequestId"]
                rtitle = esc(req["Title"])
                btns += f'<button type="button" class="btn btn-sm btn-outline-secondary btn-touch js-open-decision" data-request-id="{rid}" data-decision="Cancelled" data-title="{rtitle}">Cancel</button>'

            cards += f"""
            <div class="border rounded p-3 mb-3">
                <div class="d-flex flex-column flex-md-row justify-content-between gap-2">
                    <div>
                        <span class="badge bg-secondary-subtle text-secondary me-1">#{req['RequestId']} {esc(req['RequestType'])}</span>
                        <strong>{esc(req['Title'])}</strong>
                        <div class="small text-muted">Requester: {esc(req['FirstName'])} {esc(req['LastName'])} ({esc(req['DepartmentName'])})</div>
                    </div>
                    <div class="d-flex align-items-center gap-2">
                        <span class="badge bg-light text-dark border">{esc(req['CurrentStage'])}</span>
                        <span class="badge bg-primary-subtle text-primary">{esc(req['Status'])}</span>
                    </div>
                </div>
                <p class="small my-2">{esc(req['Details'])}</p>
                <div class="workflow-timeline small text-muted mb-2">{timeline}</div>
                <div class="d-flex flex-wrap gap-2">{btns}</div>
            </div>"""
        conn.close()

        body = f"""
        <div class="row g-4">
            <div class="col-12 col-lg-4">
                <div class="portal-card p-3 p-md-4">
                    <h1 class="h5 fw-bold mb-3">Submit Workflow Request</h1>
                    <form action="/Approvals/Create" method="post" class="needs-validation" novalidate>
                        <input type="hidden" name="__RequestVerificationToken" value="{esc(session['csrf'])}" />
                        <div class="mb-3">
                            <label class="form-label fw-semibold" for="RequestType">Request Type</label>
                            <select id="RequestType" name="RequestType" class="form-select" required>
                                <option value="Leave">Leave Request</option>
                                <option value="ProfileChange">Profile Change</option>
                                <option value="Promotion">Promotion / Role Change</option>
                            </select>
                        </div>
                        <div class="mb-3">
                            <label class="form-label fw-semibold" for="Title">Title</label>
                            <input id="Title" name="Title" class="form-control" required minlength="5" maxlength="140" placeholder="Short summary..." />
                        </div>
                        <div class="mb-3">
                            <label class="form-label fw-semibold" for="Details">Details</label>
                            <textarea id="Details" name="Details" class="form-control" rows="3" required minlength="10" maxlength="1000" placeholder="Justification & dates..."></textarea>
                        </div>
                        <button type="submit" class="btn btn-primary w-100 btn-touch">Submit for Approval</button>
                    </form>
                </div>
            </div>
            <div class="col-12 col-lg-8">
                <div class="portal-card p-3 p-md-4">
                    <h2 class="h5 fw-bold mb-3">Two-Stage Approval Queue (Manager &rarr; HR)</h2>
                    {cards}
                </div>
            </div>
        </div>
        <div class="modal fade" id="approvalDecisionModal" tabindex="-1" aria-hidden="true">
            <div class="modal-dialog"><div class="modal-content">
                <form id="approval-decision-form" action="/Approvals/Decide" method="post">
                    <div class="modal-header"><h5 class="modal-title" id="decision-modal-title">Workflow Decision</h5><button type="button" class="btn-close" data-bs-dismiss="modal"></button></div>
                    <div class="modal-body">
                        <p class="small text-muted" id="decision-request-summary"></p>
                        <input type="hidden" id="decision-request-id" name="RequestId" />
                        <input type="hidden" id="decision-type" name="Decision" />
                        <div class="mb-2">
                            <label for="decision-remarks" class="form-label fw-semibold">Reviewer Remarks</label>
                            <textarea id="decision-remarks" name="Remarks" class="form-control" rows="3" required minlength="3"></textarea>
                            <div class="invalid-feedback">Please provide audit remarks (at least 3 characters).</div>
                        </div>
                    </div>
                    <div class="modal-footer">
                        <button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">Close</button>
                        <button type="submit" class="btn btn-primary">Confirm Action</button>
                    </div>
                </form>
            </div></div>
        </div>"""
        self._send_html(200, render_layout("Approval Workflows", body, session, flash_ok, flash_err))

    def _handle_approval_create(self, session: dict, form: dict[str, str]):
        req_type = form.get("RequestType", "")
        title = form.get("Title", "").strip()
        details = form.get("Details", "").strip()
        if req_type not in ("Leave", "ProfileChange", "Promotion", "Onboarding") or len(title) < 5 or len(details) < 10:
            return self._redirect("/Approvals/Index?err=" + urllib.parse.quote("Validation failed: Title (5+ chars) and Details (10+ chars) are required."))

        conn = get_db()
        emp = conn.execute("SELECT EmployeeId, ManagerId FROM Employees WHERE UserId = ?", (session["uid"],)).fetchone()
        stage = "PendingManager" if emp["ManagerId"] else "PendingHR"
        cur = conn.execute(
            "INSERT INTO ApprovalRequests (EmployeeId, RequestType, Title, Details, CurrentStage, Status) VALUES (?, ?, ?, ?, ?, 'Pending')",
            (emp["EmployeeId"], req_type, title, details, stage),
        )
        req_id = cur.lastrowid
        conn.execute(
            "INSERT INTO ApprovalActions (RequestId, ActorUserId, Stage, Decision, Remarks) VALUES (?, ?, 'Submitted', 'Submitted', 'Submitted via Employee Portal.')",
            (req_id, session["uid"]),
        )
        conn.commit()
        conn.close()
        self._redirect("/Approvals/Index?ok=" + urllib.parse.quote(f"Request #{req_id} submitted to {stage}."))

    def _handle_approval_decide(self, session: dict, form: dict[str, str]):
        req_id_str = form.get("RequestId", "")
        decision = form.get("Decision", "")
        remarks = form.get("Remarks", "").strip()
        if not req_id_str.isdigit() or decision not in ("Approved", "Rejected", "Cancelled") or len(remarks) < 3:
            msg = "Valid RequestId, Decision, and Remarks (min 3 chars) are required."
            return self._send_json(400, {"success": False, "message": msg}) if self._is_ajax() else self._redirect("/Approvals/Index?err=" + urllib.parse.quote(msg))

        req_id = int(req_id_str)
        conn = get_db()
        row = conn.execute("""
            SELECT ar.CurrentStage, ar.Status, e.UserId AS OwnerUserId
            FROM ApprovalRequests ar JOIN Employees e ON e.EmployeeId = ar.EmployeeId
            WHERE ar.RequestId = ?
        """, (req_id,)).fetchone()
        if not row or row["Status"] != "Pending":
            conn.close()
            msg = "Request not found or already finalized."
            return self._send_json(400, {"success": False, "message": msg}) if self._is_ajax() else self._redirect("/Approvals/Index?err=" + urllib.parse.quote(msg))

        stage = row["CurrentStage"]
        role = session["role"]
        err = None
        if decision == "Cancelled":
            if row["OwnerUserId"] != session["uid"] and role != "SuperAdmin":
                err = "Only the requester or SuperAdmin may cancel."
            else:
                conn.execute("UPDATE ApprovalRequests SET CurrentStage='Completed', Status='Cancelled', UpdatedAt=datetime('now') WHERE RequestId=?", (req_id,))
        elif decision == "Rejected":
            if (stage == "PendingManager" and role not in ("Manager", "SuperAdmin")) or (stage == "PendingHR" and role not in ("HRAdmin", "SuperAdmin")):
                err = "Your role is not authorized for the current approval stage."
            else:
                conn.execute("UPDATE ApprovalRequests SET CurrentStage='Completed', Status='Rejected', UpdatedAt=datetime('now') WHERE RequestId=?", (req_id,))
        elif decision == "Approved":
            if stage == "PendingManager":
                if role not in ("Manager", "SuperAdmin"):
                    err = "Stage 1 requires Manager or SuperAdmin role."
                else:
                    conn.execute("UPDATE ApprovalRequests SET CurrentStage='PendingHR', Status='Pending', UpdatedAt=datetime('now') WHERE RequestId=?", (req_id,))
            elif stage == "PendingHR":
                if role not in ("HRAdmin", "SuperAdmin"):
                    err = "Stage 2 requires HRAdmin or SuperAdmin role."
                else:
                    conn.execute("UPDATE ApprovalRequests SET CurrentStage='Completed', Status='Approved', UpdatedAt=datetime('now') WHERE RequestId=?", (req_id,))

        if err:
            conn.close()
            return self._send_json(403, {"success": False, "message": err}) if self._is_ajax() else self._redirect("/Approvals/Index?err=" + urllib.parse.quote(err))

        conn.execute(
            "INSERT INTO ApprovalActions (RequestId, ActorUserId, Stage, Decision, Remarks) VALUES (?, ?, ?, ?, ?)",
            (req_id, session["uid"], stage, decision, remarks),
        )
        conn.commit()
        conn.close()
        msg = f"Request #{req_id} marked {decision}."
        return self._send_json(200, {"success": True, "message": msg}) if self._is_ajax() else self._redirect("/Approvals/Index?ok=" + urllib.parse.quote(msg))

    def _render_roles(self, session: dict, flash_ok: str, flash_err: str):
        conn = get_db()
        roles = conn.execute("SELECT * FROM Roles ORDER BY HierarchyLevel DESC").fetchall()
        users = conn.execute("""
            SELECT u.UserId, u.Username, u.RoleId, r.RoleName, e.FirstName, e.LastName, d.DepartmentName
            FROM Users u JOIN Roles r ON r.RoleId = u.RoleId
            LEFT JOIN Employees e ON e.UserId = u.UserId
            LEFT JOIN Departments d ON d.DepartmentId = e.DepartmentId
            ORDER BY u.Username
        """).fetchall()
        conn.close()

        cards = "".join(f"""
            <div class="col-12 col-md-6 col-xl"><div class="portal-card p-3 h-100">
                <div class="d-flex justify-content-between align-items-center mb-2">
                    <span class="role-pill role-{esc(r['RoleName'])}">{esc(r['RoleName'])}</span>
                    <span class="small text-muted">Level {r['HierarchyLevel']}</span>
                </div>
                <p class="small text-muted mb-0">{esc(r['Description'])}</p>
            </div></div>""" for r in roles)

        trs = ""
        for u in users:
            opts = "".join(f'<option value="{r["RoleId"]}" {"selected" if r["RoleId"] == u["RoleId"] else ""}>{esc(r["RoleName"])}</option>' for r in roles)
            emp_name = f"{u['FirstName']} {u['LastName']}" if u["FirstName"] else "-"
            trs += f"""
            <tr>
                <td data-label="Username" class="fw-semibold">{esc(u['Username'])}</td>
                <td data-label="Employee">{esc(emp_name)}</td>
                <td data-label="Department">{esc(u['DepartmentName'] or '-')}</td>
                <td data-label="Role"><span class="role-pill role-{esc(u['RoleName'])}">{esc(u['RoleName'])}</span></td>
                <td data-label="Assign" class="text-md-end">
                    <form action="/Roles/AssignRole" method="post" class="d-inline-flex gap-2 align-items-center">
                        <input type="hidden" name="__RequestVerificationToken" value="{esc(session['csrf'])}" />
                        <input type="hidden" name="userId" value="{u['UserId']}" />
                        <select name="roleId" class="form-select form-select-sm w-auto">{opts}</select>
                        <button type="submit" class="btn btn-sm btn-outline-primary btn-touch">Update</button>
                    </form>
                </td>
            </tr>"""

        body = f"""
        <div class="mb-4">
            <h1 class="h3 fw-bold mb-1">5-Role Access Matrix &amp; Assignment</h1>
            <p class="text-muted mb-0">Restricted to <code>SuperAdmin</code>.</p>
        </div>
        <div class="row g-3 mb-4">{cards}</div>
        <div class="portal-card p-3 p-md-4"><div class="table-responsive">
            <table class="table align-middle mobile-stack-table mb-0">
                <thead><tr><th>Username</th><th>Employee</th><th>Department</th><th>Current Role</th><th class="text-end">Assign Role</th></tr></thead>
                <tbody>{trs}</tbody>
            </table>
        </div></div>"""
        self._send_html(200, render_layout("Role Access Control", body, session, flash_ok, flash_err))

    def _handle_assign_role(self, session: dict, form: dict[str, str]):
        uid_s = form.get("userId", "")
        rid_s = form.get("roleId", "")
        if not (uid_s.isdigit() and rid_s.isdigit()):
            return self._redirect("/Roles/Index?err=" + urllib.parse.quote("Invalid user or role."))
        uid, rid = int(uid_s), int(rid_s)
        conn = get_db()
        role = conn.execute("SELECT RoleName FROM Roles WHERE RoleId = ?", (rid,)).fetchone()
        user = conn.execute("SELECT Username FROM Users WHERE UserId = ?", (uid,)).fetchone()
        if not role or not user:
            conn.close()
            return self._redirect("/Roles/Index?err=" + urllib.parse.quote("User or role not found."))
        if uid == session["uid"] and role["RoleName"] != "SuperAdmin":
            conn.close()
            return self._redirect("/Roles/Index?err=" + urllib.parse.quote("SuperAdmin cannot demote their own active session."))
        conn.execute("UPDATE Users SET RoleId = ? WHERE UserId = ?", (rid, uid))
        conn.commit()
        conn.close()
        self._redirect("/Roles/Index?ok=" + urllib.parse.quote(f"Updated {user['Username']} to role {role['RoleName']}."))


def main():
    init_db()
    port = int(os.environ.get("PORT", "8085"))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), PortalHandler)
    print(f"Employee Management Portal Preview running at http://127.0.0.1:{port}/Account/Login")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()


if __name__ == "__main__":
    main()
