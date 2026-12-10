-- ============================================================================
-- Employee Management Portal - Seed Data (5 Roles, Departments, Staff, Flows)
-- Note: PasswordHash values here are placeholders for SQL script demonstration;
--       use Security/PasswordHasher.cs PBKDF2 hashes in production deployment.
-- ============================================================================
USE EmployeeManagementPortal;
GO

INSERT INTO dbo.Roles (RoleName, Description, HierarchyLevel) VALUES
(N'SuperAdmin', N'Full platform control: role management, departments, employee records, and override approvals.', 5),
(N'HRAdmin',    N'Human Resources administrator: employee onboarding/editing and Stage 2 final HR approvals.', 4),
(N'Manager',    N'Department manager: manages direct reports and executes Stage 1 approvals.', 3),
(N'TeamLead',   N'Team lead: views department roster and recommends team submissions.', 2),
(N'Employee',   N'Standard employee: manages own profile requests and submits leave/change requests.', 1);
GO

INSERT INTO dbo.Departments (DepartmentCode, DepartmentName, CostCenter) VALUES
(N'ENG', N'Engineering',       N'CC-100'),
(N'HR',  N'Human Resources',   N'CC-200'),
(N'FIN', N'Finance & Payroll', N'CC-300'),
(N'OPS', N'Operations',        N'CC-400');
GO

-- Seed Users (one per role + extra employees)
INSERT INTO dbo.Users (Username, Email, PasswordHash, PasswordSalt, RoleId) VALUES
(N'superadmin', N'superadmin@empportal.local', N'DEMO_PBKDF2_HASH', N'DEMO_SALT', 1),
(N'hradmin',    N'hr.admin@empportal.local',   N'DEMO_PBKDF2_HASH', N'DEMO_SALT', 2),
(N'manager',    N'elena.mgr@empportal.local',  N'DEMO_PBKDF2_HASH', N'DEMO_SALT', 3),
(N'teamlead',   N'marcus.tl@empportal.local',  N'DEMO_PBKDF2_HASH', N'DEMO_SALT', 4),
(N'employee',   N'priya.dev@empportal.local',  N'DEMO_PBKDF2_HASH', N'DEMO_SALT', 5),
(N'alex.eng',   N'alex.eng@empportal.local',   N'DEMO_PBKDF2_HASH', N'DEMO_SALT', 5);
GO

INSERT INTO dbo.Employees (UserId, EmployeeCode, FirstName, LastName, Phone, JobTitle, DepartmentId, ManagerId, HireDate, Salary, EmploymentStatus) VALUES
(1, N'EMP-1001', N'Vikram', N'Rao',      N'+1-555-0101', N'VP of Platform',        1, NULL, '2020-01-15', 165000.00, N'Active'),
(2, N'EMP-1002', N'Sarah',  N'Jenkins',  N'+1-555-0102', N'HR Director',           2, 1,    '2021-03-01', 122000.00, N'Active'),
(3, N'EMP-1003', N'Elena',  N'Vance',    N'+1-555-0103', N'Engineering Manager',   1, 1,    '2021-07-12', 138000.00, N'Active'),
(4, N'EMP-1004', N'Marcus', N'Chen',     N'+1-555-0104', N'Senior Team Lead',      1, 3,    '2022-02-14', 115000.00, N'Active'),
(5, N'EMP-1005', N'Priya',  N'Nair',     N'+1-555-0105', N'Software Engineer II',  1, 3,    '2023-06-05',  96000.00, N'Active'),
(6, N'EMP-1006', N'Alex',   N'Rivera',   N'+1-555-0106', N'QA Automation Analyst', 1, 3,    '2024-01-22',  84000.00, N'Active');
GO

INSERT INTO dbo.EmployeeAddresses (EmployeeId, AddressType, Street, City, StateCode, PostalCode, Country) VALUES
(1, N'Primary', N'100 Executive Way',   N'Seattle', N'WA', N'98101', N'USA'),
(2, N'Primary', N'240 People Plaza',    N'Seattle', N'WA', N'98102', N'USA'),
(3, N'Primary', N'415 Pine St',         N'Bellevue', N'WA', N'98004', N'USA'),
(4, N'Primary', N'88 Cedar Ave',        N'Redmond', N'WA', N'98052', N'USA'),
(5, N'Primary', N'712 Lakeview Blvd',   N'Seattle', N'WA', N'98109', N'USA'),
(6, N'Primary', N'319 Harbor Dr',       N'Kirkland', N'WA', N'98033', N'USA');
GO

INSERT INTO dbo.ApprovalRequests (EmployeeId, RequestType, Title, Details, CurrentStage, Status) VALUES
(5, N'Leave',         N'Annual Leave - Dec 22 to Dec 26', N'Family holiday travel; handoff covered by Alex Rivera.', N'PendingManager', N'Pending'),
(4, N'ProfileChange', N'Update Primary Phone & Street',   N'Relocated to Kirkland apartment.',                     N'PendingHR',      N'Pending'),
(6, N'Promotion',     N'Promotion to Senior QA Engineer', N'Completed Q3 automation suite milestone.',             N'Completed',      N'Approved');
GO

INSERT INTO dbo.ApprovalActions (RequestId, ActorUserId, Stage, Decision, Remarks) VALUES
(1, 5, N'Submitted',      N'Submitted', N'Submitted leave request for year-end.'),
(2, 4, N'Submitted',      N'Submitted', N'Requested address & phone update.'),
(2, 3, N'PendingManager', N'Approved',  N'Verified relocation details; forwarding to HR.'),
(3, 3, N'Submitted',      N'Submitted', N'Manager nominated Alex for promotion.'),
(3, 3, N'PendingManager', N'Approved',  N'Stage 1 manager sign-off complete.'),
(3, 2, N'PendingHR',      N'Approved',  N'Stage 2 HR compensation band approved.');
GO
