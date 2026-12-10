#!/usr/bin/env python3
"""End-to-end verification suite for the Employee Management Portal."""
import http.client
import http.cookies
import json
import os
import re
import threading
import urllib.parse
from http.server import ThreadingHTTPServer

import server as portal_server


class TestClient:
    def __init__(self, port: int):
        self.port = port
        self.cookie = ""

    def request(self, method: str, path: str, data: dict | None = None, ajax: bool = False):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        headers = {}
        if self.cookie:
            headers["Cookie"] = self.cookie
        if ajax:
            headers["X-Requested-With"] = "XMLHttpRequest"
        body = None
        if data is not None:
            body = urllib.parse.urlencode(data)
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        conn.request(method, path, body=body, headers=headers)
        resp = conn.getresponse()
        raw = resp.read().decode("utf-8", errors="replace")
        set_cookie = resp.getheader("Set-Cookie")
        if set_cookie:
            jar = http.cookies.SimpleCookie()
            jar.load(set_cookie)
            if portal_server.COOKIE_NAME in jar:
                val = jar[portal_server.COOKIE_NAME].value
                self.cookie = f"{portal_server.COOKIE_NAME}={val}" if val else ""
        loc = resp.getheader("Location")
        conn.close()
        return resp.status, loc, raw

    def login(self, username: str, password: str = "Portal@123") -> str:
        status, loc, _ = self.request("POST", "/Account/Login", {"UsernameOrEmail": username, "Password": password})
        assert status == 302 and loc == "/Dashboard/Index", f"Login failed for {username}: {status} {loc}"
        _, _, dash_html = self.request("GET", "/Dashboard/Index")
        m = re.search(r'name="__RequestVerificationToken" value="([^"]+)"', dash_html)
        assert m, "Missing CSRF token on dashboard"
        return m.group(1)


def run_tests():
    portal_server.init_db(force_reset=True)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), portal_server.PortalHandler)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()

    try:
        anon = TestClient(port)
        # 1. Unauthenticated checks
        st, loc, _ = anon.request("GET", "/Dashboard/Index")
        assert st == 302 and loc == "/Account/Login"
        st, _, _ = anon.request("GET", "/Employees/Index", ajax=True)
        assert st == 401

        # Invalid login
        st, _, body = anon.request("POST", "/Account/Login", {"UsernameOrEmail": "employee", "Password": "wrong"})
        assert st == 200 and "Invalid credentials" in body

        # 2. Static asset serving
        st, _, css = anon.request("GET", "/Content/portal.css")
        assert st == 200 and ".mobile-stack-table" in css
        st, _, js = anon.request("GET", "/Scripts/portal.js")
        assert st == 200 and "initEmployeeDirectoryFilter" in js

        # 3. Role-scoped employee directory counts
        expected_counts = {
            "superadmin": 6,
            "hradmin": 6,
            "manager": 4,
            "teamlead": 5,
            "employee": 1,
        }
        tokens = {}
        clients = {}
        for role_user, expected_cnt in expected_counts.items():
            c = TestClient(port)
            tokens[role_user] = c.login(role_user)
            clients[role_user] = c
            st, _, raw = c.request("GET", "/Employees/Index", ajax=True)
            assert st == 200
            payload = json.loads(raw)
            assert payload["success"] is True
            assert len(payload["employees"]) == expected_cnt, f"{role_user}: expected {expected_cnt}, got {len(payload['employees'])}"

        # 4. Authorization filter enforcement
        for low_role in ("employee", "teamlead", "manager"):
            st, loc, _ = clients[low_role].request("GET", "/Employees/Create")
            assert st == 302 and loc == "/Account/AccessDenied", f"{low_role} should be blocked from Create"
            st, loc, _ = clients[low_role].request("GET", "/Roles/Index")
            assert st == 302 and loc == "/Account/AccessDenied", f"{low_role} should be blocked from Roles"

        st, loc, _ = clients["hradmin"].request("GET", "/Roles/Index")
        assert st == 302 and loc == "/Account/AccessDenied"

        # 5. Server-side validation on Employee Create
        st, _, err_html = clients["hradmin"].request("POST", "/Employees/Create", {
            "__RequestVerificationToken": tokens["hradmin"],
            "EmployeeCode": "BADCODE",
            "FirstName": "A",
            "LastName": "B",
            "Username": "newuser",
            "Email": "not-an-email",
            "InitialPassword": "123",
            "Phone": "555-0199",
            "JobTitle": "Analyst",
            "RoleId": "5",
            "DepartmentId": "1",
            "ManagerId": "3",
            "HireDate": "2026-12-01",
            "Salary": "5000",
            "Street": "1 Main St",
            "City": "Seattle",
            "StateCode": "WA",
            "PostalCode": "98101",
        })
        assert st == 400 and "EmployeeCode must match EMP-XXXX format." in err_html

        # Valid Employee Create
        st, loc, _ = clients["hradmin"].request("POST", "/Employees/Create", {
            "__RequestVerificationToken": tokens["hradmin"],
            "EmployeeCode": "EMP-1007",
            "FirstName": "Jordan",
            "LastName": "Lee",
            "Username": "jordan.lee",
            "Email": "jordan.lee@empportal.local",
            "InitialPassword": "Password@123",
            "Phone": "+1-555-0107",
            "JobTitle": "DevOps Engineer",
            "RoleId": "5",
            "DepartmentId": "1",
            "ManagerId": "3",
            "HireDate": "2026-12-01",
            "Salary": "105000",
            "Street": "500 Cloud Ave",
            "City": "Seattle",
            "StateCode": "WA",
            "PostalCode": "98101",
        })
        assert st == 302 and loc.startswith("/Employees/Index?ok="), f"Valid create failed: {st} {loc}"

        # 6. Two-stage Approval Workflow (Employee -> Manager -> HRAdmin)
        st, loc, _ = clients["employee"].request("POST", "/Approvals/Create", {
            "__RequestVerificationToken": tokens["employee"],
            "RequestType": "Leave",
            "Title": "Conference Travel PTO",
            "Details": "Attending regional engineering summit for 3 days.",
        })
        assert st == 302 and "Request #4 submitted to PendingManager" in urllib.parse.unquote(loc), f"Unexpected create redirect: {loc}"

        # HRAdmin cannot approve Stage 1 (PendingManager)
        st, _, raw = clients["hradmin"].request("POST", "/Approvals/Decide", {
            "__RequestVerificationToken": tokens["hradmin"],
            "RequestId": "4",
            "Decision": "Approved",
            "Remarks": "Trying early HR approval",
        }, ajax=True)
        assert st == 403

        # Manager approves Stage 1 -> transitions to PendingHR
        st, _, raw = clients["manager"].request("POST", "/Approvals/Decide", {
            "__RequestVerificationToken": tokens["manager"],
            "RequestId": "4",
            "Decision": "Approved",
            "Remarks": "Coverage confirmed by team lead.",
        }, ajax=True)
        assert st == 200 and json.loads(raw)["success"] is True

        # Manager cannot approve Stage 2 (PendingHR)
        st, _, raw = clients["manager"].request("POST", "/Approvals/Decide", {
            "__RequestVerificationToken": tokens["manager"],
            "RequestId": "4",
            "Decision": "Approved",
            "Remarks": "Manager trying HR stage",
        }, ajax=True)
        assert st == 403

        # HRAdmin approves Stage 2 -> Approved
        st, _, raw = clients["hradmin"].request("POST", "/Approvals/Decide", {
            "__RequestVerificationToken": tokens["hradmin"],
            "RequestId": "4",
            "Decision": "Approved",
            "Remarks": "HR PTO balance verified and approved.",
        }, ajax=True)
        assert st == 200 and json.loads(raw)["success"] is True

        # SuperAdmin Role Access page check
        st, _, roles_html = clients["superadmin"].request("GET", "/Roles/Index")
        assert st == 200 and "5-Role Access Matrix" in roles_html

        print("ALL 18 END-TO-END ASSERTIONS PASSED")
    finally:
        httpd.shutdown()
        httpd.server_close()


if __name__ == "__main__":
    run_tests()
