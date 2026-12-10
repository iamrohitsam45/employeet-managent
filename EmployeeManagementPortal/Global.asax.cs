using System;
using System.Web;
using System.Web.Mvc;
using System.Web.Optimization;
using System.Web.Routing;
using System.Web.Security;
using EmployeeManagementPortal.Security;

namespace EmployeeManagementPortal
{
    public class MvcApplication : HttpApplication
    {
        protected void Application_Start()
        {
            AreaRegistration.RegisterAllAreas();
            FilterConfig.RegisterGlobalFilters(GlobalFilters.Filters);
            RouteConfig.RegisterRoutes(RouteTable.Routes);
            BundleConfig.RegisterBundles(BundleTable.Bundles);
        }

        protected void Application_PostAuthenticateRequest(object sender, EventArgs e)
        {
            HttpCookie authCookie = Request.Cookies[FormsAuthentication.FormsCookieName];
            if (authCookie == null || string.IsNullOrEmpty(authCookie.Value))
                return;

            try
            {
                FormsAuthenticationTicket ticket = FormsAuthentication.Decrypt(authCookie.Value);
                if (ticket == null || ticket.Expired)
                    return;

                string[] parts = (ticket.UserData ?? "").Split('|');
                if (parts.Length < 3 || !int.TryParse(parts[0], out int userId))
                    return;

                var identity = new FormsIdentity(ticket);
                var principal = new PortalPrincipal(identity, userId, parts[1], parts[2]);
                HttpContext.Current.User = principal;
            }
            catch
            {
                // Ignore tampered or invalid cookies; user remains unauthenticated
            }
        }
    }
}
