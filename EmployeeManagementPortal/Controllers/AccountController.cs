using System;
using System.Data.Entity;
using System.Linq;
using System.Web.Mvc;
using EmployeeManagementPortal.DAL;
using EmployeeManagementPortal.Security;
using EmployeeManagementPortal.ViewModels;

namespace EmployeeManagementPortal.Controllers
{
    public class AccountController : Controller
    {
        private readonly PortalDbContext _db = new PortalDbContext();

        [AllowAnonymous]
        [HttpGet]
        public ActionResult Login(string returnUrl)
        {
            if (User?.Identity?.IsAuthenticated == true)
                return RedirectToAction("Index", "Dashboard");

            return View(new LoginViewModel { ReturnUrl = returnUrl });
        }

        [AllowAnonymous]
        [HttpPost]
        [ValidateAntiForgeryToken]
        public ActionResult Login(LoginViewModel model)
        {
            if (!ModelState.IsValid)
                return View(model);

            string identifier = model.UsernameOrEmail.Trim();
            var user = _db.Users
                .Include(u => u.Role)
                .Include(u => u.Employee)
                .FirstOrDefault(u => u.Username == identifier || u.Email == identifier);

            if (user == null || !user.IsActive || !PasswordHasher.VerifyPassword(model.Password, user.PasswordHash, user.PasswordSalt))
            {
                ModelState.AddModelError("", "Invalid credentials or inactive account.");
                return View(model);
            }

            user.LastLoginAt = DateTime.UtcNow;
            _db.SaveChanges();

            string fullName = user.Employee != null
                ? $"{user.Employee.FirstName} {user.Employee.LastName}"
                : user.Username;

            FormsAuthService.SignIn(Response, user, fullName, model.RememberMe);

            if (!string.IsNullOrEmpty(model.ReturnUrl) && Url.IsLocalUrl(model.ReturnUrl))
                return Redirect(model.ReturnUrl);

            return RedirectToAction("Index", "Dashboard");
        }

        [HttpPost]
        [ValidateAntiForgeryToken]
        public ActionResult Logout()
        {
            FormsAuthService.SignOut();
            return RedirectToAction("Login");
        }

        [AllowAnonymous]
        [HttpGet]
        public ActionResult AccessDenied()
        {
            Response.StatusCode = 403;
            return View();
        }

        protected override void Dispose(bool disposing)
        {
            if (disposing) _db.Dispose();
            base.Dispose(disposing);
        }
    }
}
