using System.Data.Entity;
using System.Linq;
using System.Web.Mvc;
using EmployeeManagementPortal.Filters;

namespace EmployeeManagementPortal.Controllers
{
    [RoleAuthorize("SuperAdmin")]
    public class RolesController : BasePortalController
    {
        [HttpGet]
        public ActionResult Index()
        {
            ViewBag.Roles = Repo.Context.Roles.AsNoTracking().OrderByDescending(r => r.HierarchyLevel).ToList();
            var users = Repo.Context.Users
                .Include(u => u.Role)
                .Include(u => u.Employee.Department)
                .AsNoTracking()
                .OrderBy(u => u.Username)
                .ToList();

            return View(users);
        }

        [HttpPost]
        [ValidateAntiForgeryToken]
        public ActionResult AssignRole(int userId, int roleId)
        {
            var user = Repo.Context.Users.FirstOrDefault(u => u.UserId == userId);
            var role = Repo.Context.Roles.FirstOrDefault(r => r.RoleId == roleId);
            if (user == null || role == null)
            {
                TempData["ErrorMessage"] = "Invalid user or role selection.";
                return RedirectToAction("Index");
            }

            if (user.UserId == CurrentUserId && role.RoleName != "SuperAdmin")
            {
                TempData["ErrorMessage"] = "SuperAdmin cannot demote their own active session.";
                return RedirectToAction("Index");
            }

            user.RoleId = roleId;
            Repo.Context.SaveChanges();
            TempData["SuccessMessage"] = $"Updated {user.Username} to role {role.RoleName}.";
            return RedirectToAction("Index");
        }
    }
}
