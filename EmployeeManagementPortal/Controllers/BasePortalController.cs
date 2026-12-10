using System.Web.Mvc;
using EmployeeManagementPortal.DAL;
using EmployeeManagementPortal.Security;

namespace EmployeeManagementPortal.Controllers
{
    public abstract class BasePortalController : Controller
    {
        protected PortalRepository Repo { get; } = new PortalRepository();

        protected PortalPrincipal CurrentPortalUser => User as PortalPrincipal;

        protected int CurrentUserId => CurrentPortalUser?.UserId ?? 0;

        protected string CurrentRole => CurrentPortalUser?.RoleName ?? string.Empty;

        protected string CurrentFullName => CurrentPortalUser?.FullName ?? User.Identity.Name;

        protected override void Dispose(bool disposing)
        {
            if (disposing) Repo.Dispose();
            base.Dispose(disposing);
        }
    }
}
