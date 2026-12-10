using System;
using System.Collections.Generic;
using System.Data;
using System.Data.Entity;
using System.Data.SqlClient;
using System.Linq;
using EmployeeManagementPortal.Models;
using EmployeeManagementPortal.Security;
using EmployeeManagementPortal.ViewModels;

namespace EmployeeManagementPortal.DAL
{
    public class PortalRepository : IDisposable
    {
        private readonly PortalDbContext _db = new PortalDbContext();

        public IList<EmployeeRowViewModel> GetEmployeesByRoleScope(int callerUserId, string callerRole, int? departmentId, string searchTerm)
        {
            return _db.Database.SqlQuery<EmployeeRowViewModel>(
                "EXEC dbo.usp_GetEmployeesByRoleScope @CallerUserId, @CallerRole, @DepartmentId, @SearchTerm",
                new SqlParameter("@CallerUserId", callerUserId),
                new SqlParameter("@CallerRole", callerRole),
                new SqlParameter("@DepartmentId", (object)departmentId ?? DBNull.Value),
                new SqlParameter("@SearchTerm", string.IsNullOrWhiteSpace(searchTerm) ? (object)DBNull.Value : searchTerm.Trim())
            ).ToList();
        }

        public DashboardSummaryViewModel GetDashboardSummary(int callerUserId, string callerRole, string fullName)
        {
            var summary = _db.Database.SqlQuery<DashboardSummaryViewModel>(
                "EXEC dbo.usp_GetRoleDashboardSummary @CallerUserId, @CallerRole",
                new SqlParameter("@CallerUserId", callerUserId),
                new SqlParameter("@CallerRole", callerRole)
            ).FirstOrDefault() ?? new DashboardSummaryViewModel();

            summary.CurrentRole = callerRole;
            summary.CurrentUserFullName = fullName;
            summary.RecentRequests = GetVisibleRequests(callerUserId, callerRole).Take(8).ToList();
            return summary;
        }

        public int UpsertEmployee(EmployeeFormViewModel model)
        {
            string passwordHash = null;
            string passwordSalt = null;
            if (!model.EmployeeId.HasValue || model.EmployeeId.Value == 0)
            {
                var hashed = PasswordHasher.HashPassword(model.InitialPassword);
                passwordHash = hashed.Hash;
                passwordSalt = hashed.Salt;
            }

            var outId = new SqlParameter("@OutEmployeeId", SqlDbType.Int) { Direction = ParameterDirection.Output };

            _db.Database.ExecuteSqlCommand(
                "EXEC dbo.usp_UpsertEmployee @EmployeeId, @Username, @Email, @PasswordHash, @PasswordSalt, @RoleId, " +
                "@EmployeeCode, @FirstName, @LastName, @Phone, @JobTitle, @DepartmentId, @ManagerId, @HireDate, @Salary, " +
                "@EmploymentStatus, @Street, @City, @StateCode, @PostalCode, @Country, @OutEmployeeId OUTPUT",
                new SqlParameter("@EmployeeId", (object)model.EmployeeId ?? DBNull.Value),
                new SqlParameter("@Username", model.Username.Trim()),
                new SqlParameter("@Email", model.Email.Trim()),
                new SqlParameter("@PasswordHash", (object)passwordHash ?? DBNull.Value),
                new SqlParameter("@PasswordSalt", (object)passwordSalt ?? DBNull.Value),
                new SqlParameter("@RoleId", model.RoleId),
                new SqlParameter("@EmployeeCode", model.EmployeeCode.Trim().ToUpperInvariant()),
                new SqlParameter("@FirstName", model.FirstName.Trim()),
                new SqlParameter("@LastName", model.LastName.Trim()),
                new SqlParameter("@Phone", model.Phone.Trim()),
                new SqlParameter("@JobTitle", model.JobTitle.Trim()),
                new SqlParameter("@DepartmentId", model.DepartmentId),
                new SqlParameter("@ManagerId", (object)model.ManagerId ?? DBNull.Value),
                new SqlParameter("@HireDate", model.HireDate.Date),
                new SqlParameter("@Salary", model.Salary),
                new SqlParameter("@EmploymentStatus", model.EmploymentStatus),
                new SqlParameter("@Street", model.Street.Trim()),
                new SqlParameter("@City", model.City.Trim()),
                new SqlParameter("@StateCode", model.StateCode.Trim().ToUpperInvariant()),
                new SqlParameter("@PostalCode", model.PostalCode.Trim()),
                new SqlParameter("@Country", model.Country.Trim()),
                outId
            );

            return (int)outId.Value;
        }

        public void ProcessApprovalStep(int requestId, int actorUserId, string actorRole, string decision, string remarks)
        {
            _db.Database.ExecuteSqlCommand(
                "EXEC dbo.usp_ProcessApprovalStep @RequestId, @ActorUserId, @ActorRole, @Decision, @Remarks",
                new SqlParameter("@RequestId", requestId),
                new SqlParameter("@ActorUserId", actorUserId),
                new SqlParameter("@ActorRole", actorRole),
                new SqlParameter("@Decision", decision),
                new SqlParameter("@Remarks", remarks.Trim())
            );
        }

        public IList<ApprovalRequest> GetVisibleRequests(int callerUserId, string callerRole)
        {
            var callerEmp = _db.Employees.AsNoTracking().FirstOrDefault(e => e.UserId == callerUserId);
            int callerEmpId = callerEmp?.EmployeeId ?? 0;
            int callerDeptId = callerEmp?.DepartmentId ?? 0;

            var query = _db.ApprovalRequests
                .Include(r => r.Employee.Department)
                .Include(r => r.Actions.Select(a => a.ActorUser))
                .AsNoTracking();

            if (callerRole == "Manager")
            {
                query = query.Where(r => r.Employee.ManagerId == callerEmpId || r.EmployeeId == callerEmpId);
            }
            else if (callerRole == "TeamLead")
            {
                query = query.Where(r => r.Employee.DepartmentId == callerDeptId);
            }
            else if (callerRole == "Employee")
            {
                query = query.Where(r => r.Employee.UserId == callerUserId);
            }

            return query.OrderByDescending(r => r.CreatedAt).ToList();
        }

        public PortalDbContext Context => _db;

        public void Dispose() => _db.Dispose();
    }
}
