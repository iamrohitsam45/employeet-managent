using System.Web.Mvc;
using EmployeeManagementPortal.Filters;

namespace EmployeeManagementPortal.Controllers
{
    [RoleAuthorize("SuperAdmin", "HRAdmin", "Manager", "TeamLead", "Employee")]
    public class DashboardController : BasePortalController
    {
        [HttpGet]
        public ActionResult Index()
        {
            var summary = Repo.GetDashboardSummary(CurrentUserId, CurrentRole, CurrentFullName);
            return View(summary);
        }
    }
}
