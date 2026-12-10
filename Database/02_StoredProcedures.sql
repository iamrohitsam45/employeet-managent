-- ============================================================================
-- Employee Management Portal - SQL Server Stored Procedures
-- ============================================================================
USE EmployeeManagementPortal;
GO

-- 1. Role-scoped employee directory query with search & department filter
CREATE OR ALTER PROCEDURE dbo.usp_GetEmployeesByRoleScope
    @CallerUserId   INT,
    @CallerRole     NVARCHAR(50),
    @DepartmentId   INT           = NULL,
    @SearchTerm     NVARCHAR(100) = NULL
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @CallerEmployeeId INT;
    DECLARE @CallerDeptId     INT;

    SELECT
        @CallerEmployeeId = e.EmployeeId,
        @CallerDeptId     = e.DepartmentId
    FROM dbo.Employees e
    WHERE e.UserId = @CallerUserId;

    SELECT
        e.EmployeeId,
        e.UserId,
        e.EmployeeCode,
        e.FirstName,
        e.LastName,
        u.Username,
        u.Email,
        r.RoleName,
        e.Phone,
        e.JobTitle,
        e.DepartmentId,
        d.DepartmentCode,
        d.DepartmentName,
        e.ManagerId,
        CONCAT(m.FirstName, N' ', m.LastName) AS ManagerName,
        e.HireDate,
        e.Salary,
        e.EmploymentStatus,
        u.IsActive
    FROM dbo.Employees e
    INNER JOIN dbo.Users u       ON u.UserId = e.UserId
    INNER JOIN dbo.Roles r       ON r.RoleId = u.RoleId
    INNER JOIN dbo.Departments d ON d.DepartmentId = e.DepartmentId
    LEFT  JOIN dbo.Employees m   ON m.EmployeeId = e.ManagerId
    WHERE
        (@DepartmentId IS NULL OR e.DepartmentId = @DepartmentId)
        AND (
            @SearchTerm IS NULL
            OR e.EmployeeCode LIKE N'%' + @SearchTerm + N'%'
            OR e.FirstName    LIKE N'%' + @SearchTerm + N'%'
            OR e.LastName     LIKE N'%' + @SearchTerm + N'%'
            OR u.Email        LIKE N'%' + @SearchTerm + N'%'
            OR e.JobTitle     LIKE N'%' + @SearchTerm + N'%'
        )
        AND (
            @CallerRole IN (N'SuperAdmin', N'HRAdmin')
            OR (@CallerRole = N'Manager'  AND (e.ManagerId = @CallerEmployeeId OR e.EmployeeId = @CallerEmployeeId))
            OR (@CallerRole = N'TeamLead' AND (e.DepartmentId = @CallerDeptId))
            OR (@CallerRole = N'Employee' AND e.UserId = @CallerUserId)
        )
    ORDER BY e.EmployeeCode ASC;
END
GO

-- 2. Atomic Upsert for User + Employee + Primary Address
CREATE OR ALTER PROCEDURE dbo.usp_UpsertEmployee
    @EmployeeId       INT           = NULL,
    @Username         NVARCHAR(64),
    @Email            NVARCHAR(160),
    @PasswordHash     NVARCHAR(256) = NULL,
    @PasswordSalt     NVARCHAR(128) = NULL,
    @RoleId           INT,
    @EmployeeCode     NVARCHAR(20),
    @FirstName        NVARCHAR(80),
    @LastName         NVARCHAR(80),
    @Phone            NVARCHAR(24),
    @JobTitle         NVARCHAR(100),
    @DepartmentId     INT,
    @ManagerId        INT           = NULL,
    @HireDate         DATE,
    @Salary           DECIMAL(12,2),
    @EmploymentStatus NVARCHAR(24),
    @Street           NVARCHAR(160),
    @City             NVARCHAR(80),
    @StateCode        NVARCHAR(40),
    @PostalCode       NVARCHAR(20),
    @Country          NVARCHAR(60)  = N'USA',
    @OutEmployeeId    INT OUTPUT
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    BEGIN TRANSACTION;

    IF @EmployeeId IS NULL OR @EmployeeId = 0
    BEGIN
        INSERT INTO dbo.Users (Username, Email, PasswordHash, PasswordSalt, RoleId, IsActive)
        VALUES (@Username, @Email, @PasswordHash, @PasswordSalt, @RoleId, 1);

        DECLARE @NewUserId INT = SCOPE_IDENTITY();

        INSERT INTO dbo.Employees (
            UserId, EmployeeCode, FirstName, LastName, Phone, JobTitle,
            DepartmentId, ManagerId, HireDate, Salary, EmploymentStatus
        )
        VALUES (
            @NewUserId, @EmployeeCode, @FirstName, @LastName, @Phone, @JobTitle,
            @DepartmentId, @ManagerId, @HireDate, @Salary, @EmploymentStatus
        );

        SET @OutEmployeeId = SCOPE_IDENTITY();

        INSERT INTO dbo.EmployeeAddresses (EmployeeId, AddressType, Street, City, StateCode, PostalCode, Country)
        VALUES (@OutEmployeeId, N'Primary', @Street, @City, @StateCode, @PostalCode, @Country);
    END
    ELSE
    BEGIN
        DECLARE @ExistingUserId INT;
        SELECT @ExistingUserId = UserId FROM dbo.Employees WHERE EmployeeId = @EmployeeId;

        IF @ExistingUserId IS NULL
        BEGIN
            RAISERROR(N'Employee not found.', 16, 1);
        END

        UPDATE dbo.Users
        SET Email  = @Email,
            RoleId = @RoleId
        WHERE UserId = @ExistingUserId;

        UPDATE dbo.Employees
        SET EmployeeCode     = @EmployeeCode,
            FirstName        = @FirstName,
            LastName         = @LastName,
            Phone            = @Phone,
            JobTitle         = @JobTitle,
            DepartmentId     = @DepartmentId,
            ManagerId        = @ManagerId,
            HireDate         = @HireDate,
            Salary           = @Salary,
            EmploymentStatus = @EmploymentStatus,
            UpdatedAt        = SYSUTCDATETIME()
        WHERE EmployeeId = @EmployeeId;

        MERGE dbo.EmployeeAddresses AS target
        USING (SELECT @EmployeeId AS EmployeeId, N'Primary' AS AddressType) AS src
        ON (target.EmployeeId = src.EmployeeId AND target.AddressType = src.AddressType)
        WHEN MATCHED THEN
            UPDATE SET Street = @Street, City = @City, StateCode = @StateCode, PostalCode = @PostalCode, Country = @Country
        WHEN NOT MATCHED THEN
            INSERT (EmployeeId, AddressType, Street, City, StateCode, PostalCode, Country)
            VALUES (@EmployeeId, N'Primary', @Street, @City, @StateCode, @PostalCode, @Country);

        SET @OutEmployeeId = @EmployeeId;
    END

    COMMIT TRANSACTION;
END
GO

-- 3. Multi-stage Approval State Machine Transition + Audit Log
CREATE OR ALTER PROCEDURE dbo.usp_ProcessApprovalStep
    @RequestId    INT,
    @ActorUserId  INT,
    @ActorRole    NVARCHAR(50),
    @Decision     NVARCHAR(24), -- 'Approved', 'Rejected', 'Cancelled'
    @Remarks      NVARCHAR(500)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    BEGIN TRANSACTION;

    DECLARE @CurrentStage NVARCHAR(32);
    DECLARE @Status       NVARCHAR(24);
    DECLARE @OwnerUserId  INT;

    SELECT
        @CurrentStage = ar.CurrentStage,
        @Status       = ar.Status,
        @OwnerUserId  = e.UserId
    FROM dbo.ApprovalRequests ar
    INNER JOIN dbo.Employees e ON e.EmployeeId = ar.EmployeeId
    WHERE ar.RequestId = @RequestId;

    IF @Status IS NULL
        RAISERROR(N'Approval request not found.', 16, 1);

    IF @Status <> N'Pending'
        RAISERROR(N'Approval request is already finalized.', 16, 1);

    IF @Decision = N'Cancelled'
    BEGIN
        IF @OwnerUserId <> @ActorUserId AND @ActorRole <> N'SuperAdmin'
            RAISERROR(N'Only the requester or SuperAdmin may cancel a request.', 16, 1);

        UPDATE dbo.ApprovalRequests
        SET CurrentStage = N'Completed', Status = N'Cancelled', UpdatedAt = SYSUTCDATETIME()
        WHERE RequestId = @RequestId;
    END
    ELSE IF @Decision = N'Rejected'
    BEGIN
        IF (@CurrentStage = N'PendingManager' AND @ActorRole NOT IN (N'Manager', N'SuperAdmin'))
        OR (@CurrentStage = N'PendingHR'      AND @ActorRole NOT IN (N'HRAdmin', N'SuperAdmin'))
            RAISERROR(N'Caller role is not authorized for the current approval stage.', 16, 1);

        UPDATE dbo.ApprovalRequests
        SET CurrentStage = N'Completed', Status = N'Rejected', UpdatedAt = SYSUTCDATETIME()
        WHERE RequestId = @RequestId;
    END
    ELSE IF @Decision = N'Approved'
    BEGIN
        IF @CurrentStage = N'PendingManager'
        BEGIN
            IF @ActorRole NOT IN (N'Manager', N'SuperAdmin')
                RAISERROR(N'Stage 1 requires Manager or SuperAdmin role.', 16, 1);

            UPDATE dbo.ApprovalRequests
            SET CurrentStage = N'PendingHR', Status = N'Pending', UpdatedAt = SYSUTCDATETIME()
            WHERE RequestId = @RequestId;
        END
        ELSE IF @CurrentStage = N'PendingHR'
        BEGIN
            IF @ActorRole NOT IN (N'HRAdmin', N'SuperAdmin')
                RAISERROR(N'Stage 2 requires HRAdmin or SuperAdmin role.', 16, 1);

            UPDATE dbo.ApprovalRequests
            SET CurrentStage = N'Completed', Status = N'Approved', UpdatedAt = SYSUTCDATETIME()
            WHERE RequestId = @RequestId;
        END
    END
    ELSE
    BEGIN
        RAISERROR(N'Invalid workflow decision.', 16, 1);
    END

    INSERT INTO dbo.ApprovalActions (RequestId, ActorUserId, Stage, Decision, Remarks)
    VALUES (@RequestId, @ActorUserId, @CurrentStage, @Decision, @Remarks);

    COMMIT TRANSACTION;
END
GO

-- 4. Dashboard KPI Summary Procedure
CREATE OR ALTER PROCEDURE dbo.usp_GetRoleDashboardSummary
    @CallerUserId INT,
    @CallerRole   NVARCHAR(50)
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @CallerEmployeeId INT;
    SELECT @CallerEmployeeId = EmployeeId FROM dbo.Employees WHERE UserId = @CallerUserId;

    SELECT
        (SELECT COUNT(*) FROM dbo.Employees WHERE EmploymentStatus = N'Active') AS ActiveEmployees,
        (SELECT COUNT(*) FROM dbo.Departments WHERE IsActive = 1) AS ActiveDepartments,
        (SELECT COUNT(*) FROM dbo.ApprovalRequests WHERE Status = N'Pending') AS TotalPendingRequests,
        (SELECT COUNT(*) FROM dbo.ApprovalRequests ar
            INNER JOIN dbo.Employees e ON e.EmployeeId = ar.EmployeeId
            WHERE ar.Status = N'Pending'
              AND (
                  (@CallerRole = N'SuperAdmin')
                  OR (@CallerRole = N'Manager' AND ar.CurrentStage = N'PendingManager' AND e.ManagerId = @CallerEmployeeId)
                  OR (@CallerRole = N'HRAdmin' AND ar.CurrentStage = N'PendingHR')
              )
        ) AS ActionableQueueCount,
        (SELECT COUNT(*) FROM dbo.ApprovalRequests WHERE EmployeeId = @CallerEmployeeId AND Status = N'Pending') AS MyPendingRequests;
END
GO
