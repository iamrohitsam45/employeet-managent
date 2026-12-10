using System;
using System.Linq;
using System.Net;
using System.Web;
using System.Web.Mvc;
using System.Web.Routing;
using EmployeeManagementPortal.Security;

namespace EmployeeManagementPortal.Filters
{
    [AttributeUsage(AttributeTargets.Class | AttributeTargets.Method, AllowMultiple = true)]
    public class RoleAuthorizeAttribute : AuthorizeAttribute
    {
        public RoleAuthorizeAttribute(params string[] allowedRoles)
        {
            if (allowedRoles != null && allowedRoles.Length > 0)
            {
                Roles = string.Join(",", allowedRoles);
            }
        }

        protected override bool AuthorizeCore(HttpContextBase httpContext)
        {
            if (httpContext?.User?.Identity == null || !httpContext.User.Identity.IsAuthenticated)
                return false;

            if (string.IsNullOrWhiteSpace(Roles))
                return true;

            var allowed = Roles.Split(new[] { ',' }, StringSplitOptions.RemoveEmptyEntries)
                               .Select(r => r.Trim());

            if (httpContext.User is PortalPrincipal portalUser)
            {
                return allowed.Contains(portalUser.RoleName, StringComparer.OrdinalIgnoreCase);
            }

            return allowed.Any(role => httpContext.User.IsInRole(role));
        }

        protected override void HandleUnauthorizedRequest(AuthorizationContext filterContext)
        {
            var request = filterContext.HttpContext.Request;
            bool isAuthenticated = filterContext.HttpContext.User?.Identity?.IsAuthenticated == true;

            if (request.IsAjaxRequest())
            {
                filterContext.Result = new JsonResult
                {
                    Data = new
                    {
                        success = false,
                        message = isAuthenticated ? "Access denied for your role." : "Authentication required."
                    },
                    JsonRequestBehavior = JsonRequestBehavior.AllowGet
                };
                filterContext.HttpContext.Response.StatusCode = isAuthenticated
                    ? (int)HttpStatusCode.Forbidden
                    : (int)HttpStatusCode.Unauthorized;
                return;
            }

            if (isAuthenticated)
            {
                filterContext.Result = new RedirectToRouteResult(
                    new RouteValueDictionary(new { controller = "Account", action = "AccessDenied" }));
            }
            else
            {
                base.HandleUnauthorizedRequest(filterContext);
            }
        }
    }
}
