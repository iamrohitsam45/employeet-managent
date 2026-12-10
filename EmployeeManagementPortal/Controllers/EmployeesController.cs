using System;
using System.Data.Entity;
using System.Linq;
using System.Web.Mvc;
using EmployeeManagementPortal.Filters;
using EmployeeManagementPortal.ViewModels;

namespace EmployeeManagementPortal.Controllers
{
    [RoleAuthorize("SuperAdmin", "HRAdmin", "Manager", "TeamLead", "Employee")]
    public class EmployeesController : BasePortalController
    {
        [HttpGet]
        public ActionResult Index(int? departmentId, string search)
        {
            ViewBag.Departments = Repo.Context.Departments.AsNoTracking().Where(d => d.IsActive).OrderBy(d => d.DepartmentName).ToList();
            ViewBag.SelectedDepartmentId = departmentId;
            ViewBag.SearchTerm = search;

            var rows = Repo.GetEmployeesByRoleScope(CurrentUserId, CurrentRole, departmentId, search);
            if (Request.IsAjaxRequest())
            {
                return Json(new { success = true, employees = rows }, JsonRequestBehavior.AllowGet);
            }

            return View(rows);
        }

        [RoleAuthorize("SuperAdmin", "HRAdmin")]
        [HttpGet]
        public ActionResult Create()
        {
            var vm = PopulateDropdowns(new EmployeeFormViewModel());
            return View("Form", vm);
        }

        [RoleAuthorize("SuperAdmin", "HRAdmin")]
        [HttpPost]
        [ValidateAntiForgeryToken]
        public ActionResult Create(EmployeeFormViewModel model)
        {
            ValidateUniqueness(model);
            if (!ModelState.IsValid)
                return View("Form", PopulateDropdowns(model));

            Repo.UpsertEmployee(model);
            TempData["SuccessMessage"] = $"Employee {model.FirstName} {model.LastName} created successfully.";
            return RedirectToAction("Index");
        }

        [RoleAuthorize("SuperAdmin", "HRAdmin")]
        [HttpGet]
        public ActionResult Edit(int id)
        {
            var emp = Repo.Context.Employees
                .Include(e => e.User)
                .Include(e => e.Addresses)
                .AsNoTracking()
                .FirstOrDefault(e => e.EmployeeId == id);

            if (emp == null) return HttpNotFound();

            var addr = emp.Addresses.FirstOrDefault(a => a.AddressType == "Primary");
            var vm = new EmployeeFormViewModel
            {
                EmployeeId = emp.EmployeeId,
                Username = emp.User.Username,
                Email = emp.User.Email,
                RoleId = emp.User.RoleId,
                EmployeeCode = emp.EmployeeCode,
                FirstName = emp.FirstName,
                LastName = emp.LastName,
                Phone = emp.Phone,
                JobTitle = emp.JobTitle,
                DepartmentId = emp.DepartmentId,
                ManagerId = emp.ManagerId,
                HireDate = emp.HireDate,
                Salary = emp.Salary,
                EmploymentStatus = emp.EmploymentStatus,
                Street = addr?.Street ?? string.Empty,
                City = addr?.City ?? string.Empty,
                StateCode = addr?.StateCode ?? string.Empty,
                PostalCode = addr?.PostalCode ?? string.Empty,
                Country = addr?.Country ?? "USA"
            };

            return View("Form", PopulateDropdowns(vm));
        }

        [RoleAuthorize("SuperAdmin", "HRAdmin")]
        [HttpPost]
        [ValidateAntiForgeryToken]
        public ActionResult Edit(EmployeeFormViewModel model)
        {
            ValidateUniqueness(model);
            if (!ModelState.IsValid)
                return View("Form", PopulateDropdowns(model));

            Repo.UpsertEmployee(model);
            TempData["SuccessMessage"] = $"Employee {model.FirstName} {model.LastName} updated.";
            return RedirectToAction("Index");
        }

        private void ValidateUniqueness(EmployeeFormViewModel model)
        {
            int empId = model.EmployeeId ?? 0;
            if (Repo.Context.Employees.Any(e => e.EmployeeCode == model.EmployeeCode && e.EmployeeId != empId))
            {
                ModelState.AddModelError(nameof(model.EmployeeCode), "Employee code is already in use.");
            }

            int? existingUserId = empId > 0
                ? Repo.Context.Employees.Where(e => e.EmployeeId == empId).Select(e => (int?)e.UserId).FirstOrDefault()
                : null;

            if (Repo.Context.Users.Any(u => u.Email == model.Email && (!existingUserId.HasValue || u.UserId != existingUserId.Value)))
            {
                ModelState.AddModelError(nameof(model.Email), "Email address is already registered.");
            }

            if (empId == 0 && Repo.Context.Users.Any(u => u.Username == model.Username))
            {
                ModelState.AddModelError(nameof(model.Username), "Username is already taken.");
            }
        }

        private EmployeeFormViewModel PopulateDropdowns(EmployeeFormViewModel vm)
        {
            vm.AvailableRoles = Repo.Context.Roles.AsNoTracking().OrderByDescending(r => r.HierarchyLevel).ToList();
            vm.AvailableDepartments = Repo.Context.Departments.AsNoTracking().Where(d => d.IsActive).OrderBy(d => d.DepartmentName).ToList();
            vm.AvailableManagers = Repo.GetEmployeesByRoleScope(CurrentUserId, "SuperAdmin", null, null)
                .Where(e => !vm.EmployeeId.HasValue || e.EmployeeId != vm.EmployeeId.Value)
                .ToList();
            return vm;
        }
    }
}
