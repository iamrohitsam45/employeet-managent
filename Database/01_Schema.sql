-- ============================================================================
-- Employee Management Portal - Normalized SQL Server Schema (3NF)
-- Target: Microsoft SQL Server 2016+
-- Eliminates repeating groups and transitive dependencies:
--   Roles <-> Users <-> Employees <-> EmployeeAddresses
--   Departments <-> Employees
--   Employees -> ApprovalRequests -> ApprovalActions
-- ============================================================================

IF DB_ID(N'EmployeeManagementPortal') IS NULL
BEGIN
    CREATE DATABASE EmployeeManagementPortal;
END
GO

USE EmployeeManagementPortal;
GO

-- 1. Roles Lookup Table (5 core roles)
CREATE TABLE dbo.Roles (
    RoleId          INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_Roles PRIMARY KEY,
    RoleName        NVARCHAR(50)      NOT NULL CONSTRAINT UQ_Roles_RoleName UNIQUE,
    Description     NVARCHAR(250)     NOT NULL,
    HierarchyLevel  INT               NOT NULL CONSTRAINT CK_Roles_Hierarchy CHECK (HierarchyLevel BETWEEN 1 AND 5)
);
GO

-- 2. Departments Lookup Table (normalizes department attributes out of Employees)
CREATE TABLE dbo.Departments (
    DepartmentId    INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_Departments PRIMARY KEY,
    DepartmentCode  NVARCHAR(16)      NOT NULL CONSTRAINT UQ_Departments_Code UNIQUE,
    DepartmentName  NVARCHAR(100)     NOT NULL CONSTRAINT UQ_Departments_Name UNIQUE,
    CostCenter      NVARCHAR(32)      NOT NULL,
    IsActive        BIT               NOT NULL CONSTRAINT DF_Departments_IsActive DEFAULT (1)
);
GO

-- 3. Users Table (authentication & role assignment separated from HR profile)
CREATE TABLE dbo.Users (
    UserId          INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_Users PRIMARY KEY,
    Username        NVARCHAR(64)      NOT NULL CONSTRAINT UQ_Users_Username UNIQUE,
    Email           NVARCHAR(160)     NOT NULL CONSTRAINT UQ_Users_Email UNIQUE,
    PasswordHash    NVARCHAR(256)     NOT NULL,
    PasswordSalt    NVARCHAR(128)     NOT NULL,
    RoleId          INT               NOT NULL CONSTRAINT FK_Users_Roles REFERENCES dbo.Roles(RoleId),
    IsActive        BIT               NOT NULL CONSTRAINT DF_Users_IsActive DEFAULT (1),
    LastLoginAt     DATETIME2(0)      NULL,
    CreatedAt       DATETIME2(0)      NOT NULL CONSTRAINT DF_Users_CreatedAt DEFAULT (SYSUTCDATETIME())
);
GO

-- 4. Employees Table (HR & organizational hierarchy)
CREATE TABLE dbo.Employees (
    EmployeeId       INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_Employees PRIMARY KEY,
    UserId           INT               NOT NULL CONSTRAINT UQ_Employees_UserId UNIQUE
                                                CONSTRAINT FK_Employees_Users REFERENCES dbo.Users(UserId),
    EmployeeCode     NVARCHAR(20)      NOT NULL CONSTRAINT UQ_Employees_Code UNIQUE,
    FirstName        NVARCHAR(80)      NOT NULL,
    LastName         NVARCHAR(80)      NOT NULL,
    Phone            NVARCHAR(24)      NOT NULL,
    JobTitle         NVARCHAR(100)     NOT NULL,
    DepartmentId     INT               NOT NULL CONSTRAINT FK_Employees_Departments REFERENCES dbo.Departments(DepartmentId),
    ManagerId        INT               NULL     CONSTRAINT FK_Employees_Manager REFERENCES dbo.Employees(EmployeeId),
    HireDate         DATE              NOT NULL,
    Salary           DECIMAL(12,2)     NOT NULL CONSTRAINT CK_Employees_Salary CHECK (Salary >= 0),
    EmploymentStatus NVARCHAR(24)      NOT NULL CONSTRAINT DF_Employees_Status DEFAULT ('Active')
                                                CONSTRAINT CK_Employees_Status CHECK (EmploymentStatus IN ('Active', 'OnLeave', 'Terminated')),
    UpdatedAt        DATETIME2(0)      NOT NULL CONSTRAINT DF_Employees_UpdatedAt DEFAULT (SYSUTCDATETIME())
);
GO

CREATE NONCLUSTERED INDEX IX_Employees_DepartmentId ON dbo.Employees(DepartmentId) INCLUDE (EmployeeCode, FirstName, LastName, JobTitle, EmploymentStatus);
CREATE NONCLUSTERED INDEX IX_Employees_ManagerId    ON dbo.Employees(ManagerId);
GO

-- 5. EmployeeAddresses Table (3NF separation for Primary / Emergency addresses)
CREATE TABLE dbo.EmployeeAddresses (
    AddressId       INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_EmployeeAddresses PRIMARY KEY,
    EmployeeId      INT               NOT NULL CONSTRAINT FK_EmployeeAddresses_Employees REFERENCES dbo.Employees(EmployeeId) ON DELETE CASCADE,
    AddressType     NVARCHAR(20)      NOT NULL CONSTRAINT CK_EmployeeAddresses_Type CHECK (AddressType IN ('Primary', 'Mailing')),
    Street          NVARCHAR(160)     NOT NULL,
    City            NVARCHAR(80)      NOT NULL,
    StateCode       NVARCHAR(40)      NOT NULL,
    PostalCode      NVARCHAR(20)      NOT NULL,
    Country         NVARCHAR(60)      NOT NULL CONSTRAINT DF_EmployeeAddresses_Country DEFAULT ('USA'),
    CONSTRAINT UQ_EmployeeAddresses_EmpType UNIQUE (EmployeeId, AddressType)
);
GO

-- 6. ApprovalRequests Table (multi-stage workflow requests)
CREATE TABLE dbo.ApprovalRequests (
    RequestId       INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_ApprovalRequests PRIMARY KEY,
    EmployeeId      INT               NOT NULL CONSTRAINT FK_ApprovalRequests_Employees REFERENCES dbo.Employees(EmployeeId),
    RequestType     NVARCHAR(32)      NOT NULL CONSTRAINT CK_ApprovalRequests_Type CHECK (RequestType IN ('Leave', 'ProfileChange', 'Promotion', 'Onboarding')),
    Title           NVARCHAR(140)     NOT NULL,
    Details         NVARCHAR(1000)    NOT NULL,
    PayloadJson     NVARCHAR(MAX)     NULL,
    CurrentStage    NVARCHAR(32)      NOT NULL CONSTRAINT DF_ApprovalRequests_Stage DEFAULT ('PendingManager')
                                               CONSTRAINT CK_ApprovalRequests_Stage CHECK (CurrentStage IN ('PendingManager', 'PendingHR', 'Completed')),
    Status          NVARCHAR(24)      NOT NULL CONSTRAINT DF_ApprovalRequests_Status DEFAULT ('Pending')
                                               CONSTRAINT CK_ApprovalRequests_Status CHECK (Status IN ('Pending', 'Approved', 'Rejected', 'Cancelled')),
    CreatedAt       DATETIME2(0)      NOT NULL CONSTRAINT DF_ApprovalRequests_CreatedAt DEFAULT (SYSUTCDATETIME()),
    UpdatedAt       DATETIME2(0)      NOT NULL CONSTRAINT DF_ApprovalRequests_UpdatedAt DEFAULT (SYSUTCDATETIME())
);
GO

CREATE NONCLUSTERED INDEX IX_ApprovalRequests_StageStatus ON dbo.ApprovalRequests(CurrentStage, Status) INCLUDE (EmployeeId, RequestType, CreatedAt);
GO

-- 7. ApprovalActions Table (immutable workflow audit trail)
CREATE TABLE dbo.ApprovalActions (
    ActionId        INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_ApprovalActions PRIMARY KEY,
    RequestId       INT               NOT NULL CONSTRAINT FK_ApprovalActions_Requests REFERENCES dbo.ApprovalRequests(RequestId) ON DELETE CASCADE,
    ActorUserId     INT               NOT NULL CONSTRAINT FK_ApprovalActions_Users REFERENCES dbo.Users(UserId),
    Stage           NVARCHAR(32)      NOT NULL,
    Decision        NVARCHAR(24)      NOT NULL CONSTRAINT CK_ApprovalActions_Decision CHECK (Decision IN ('Submitted', 'Approved', 'Rejected', 'Cancelled')),
    Remarks         NVARCHAR(500)     NULL,
    ActionAt        DATETIME2(0)      NOT NULL CONSTRAINT DF_ApprovalActions_ActionAt DEFAULT (SYSUTCDATETIME())
);
GO
