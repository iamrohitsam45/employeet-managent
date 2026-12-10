# Employee Management Portal

Full-stack **ASP.NET MVC 5 (.NET Framework 4.8)**, **Entity Framework 6**, **SQL Server**, **jQuery**, and **Bootstrap 5** architecture covering employee records, 5-role access control, and a two-stage approval workflow — plus a zero-dependency local Python/SQLite preview server so you can run and interact with the portal immediately on macOS/Linux.

## Architecture Overview

```
employee-management-portal/
├── Database/
│   ├── 01_Schema.sql              # Normalized 3NF SQL Server tables & constraints
│   ├── 02_StoredProcedures.sql    # Role-scoped directory, atomic upsert, workflow SPs
│   └── 03_SeedData.sql            # 5 roles, departments, staff hierarchy, sample flows
├── EmployeeManagementPortal/      # ASP.NET MVC 5 (.NET Framework 4.8) Application
│   ├── App_Start/                 # RouteConfig, FilterConfig, BundleConfig
│   ├── Content/portal.css         # Mobile-first CSS3 & stacked responsive tables
│   ├── Controllers/               # Account, Dashboard, Employees, Approvals, Roles
│   ├── DAL/                       # PortalDbContext, Fluent Configurations, PortalRepository
│   ├── Filters/                   # Custom [RoleAuthorize] attribute (401/403 + AJAX)
│   ├── Models/                    # 3NF entities + DataAnnotations + IValidatableObject
│   ├── Scripts/portal.js          # Debounced jQuery AJAX filtering & approval modal
│   ├── Security/                  # PBKDF2 PasswordHasher & FormsAuthService
│   ├── ViewModels/                # Strongly typed form & dashboard ViewModels
│   ├── Views/                     # Razor .cshtml views (Bootstrap 5 + jQuery)
│   ├── Global.asax.cs             # FormsAuthenticationTicket -> PortalPrincipal
│   └── Web.config                 # Forms auth & SQL Server connection string
└── preview/
    └── server.py                  # Runnable local mirror server (Python stdlib + SQLite)
```

## 5-Role Permission & Workflow Matrix

| Role | Employee Directory Scope | Create / Edit Employees | Stage 1 Approval (`PendingManager`) | Stage 2 Final Approval (`PendingHR`) | Role Assignment |
|---|---|---|---|---|---|
| **SuperAdmin** | All employees | Yes | Yes (override) | Yes (override) | Yes |
| **HRAdmin** | All employees | Yes | No | Yes | No |
| **Manager** | Direct reports + self | No | Yes | No | No |
| **TeamLead** | Department roster | No | No | No | No |
| **Employee** | Self only | No (submit request) | No | No | No |

## Running the Local Preview (macOS / Linux)

Because `.NET Framework 4.8` and `SQL Server` run natively on Windows/IIS, the `preview/server.py` server mirrors the exact routes, 3NF SQLite schema, 5-role RBAC rules, server-side validation, and serves the live `portal.css` & `portal.js` frontend:

```bash
python3 preview/server.py
```

Then open `http://127.0.0.1:8085/Account/Login` and use the quick-login buttons (`Portal@123`) for:
- `superadmin` (SuperAdmin)
- `hradmin` (HRAdmin)
- `manager` (Manager)
- `teamlead` (TeamLead)
- `employee` (Employee)

## Deploying the ASP.NET MVC Solution (Windows / Visual Studio)

1. Execute `Database/01_Schema.sql`, `Database/02_StoredProcedures.sql`, and `Database/03_SeedData.sql` against SQL Server / SQLEXPRESS.
2. Open `EmployeeManagementPortal.sln` in Visual Studio 2022 and restore NuGet packages (`EntityFramework 6`, `Microsoft.AspNet.Mvc 5.2.9`, `Microsoft.AspNet.Web.Optimization`).
3. Update `PortalConnection` in `EmployeeManagementPortal/Web.config` if needed and press **F5** to launch under IIS Express.
# employeet-managent
