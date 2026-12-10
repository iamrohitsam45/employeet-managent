using System;
using System.Security.Cryptography;
using System.Security.Principal;
using System.Web;
using System.Web.Security;
using EmployeeManagementPortal.Models;

namespace EmployeeManagementPortal.Security
{
    public class PortalPrincipal : GenericPrincipal
    {
        public int UserId { get; }
        public string RoleName { get; }
        public string FullName { get; }

        public PortalPrincipal(IIdentity identity, int userId, string roleName, string fullName)
            : base(identity, new[] { roleName })
        {
            UserId = userId;
            RoleName = roleName;
            FullName = fullName;
        }
    }

    public static class PasswordHasher
    {
        private const int SaltSize = 16;
        private const int KeySize = 32;
        private const int Iterations = 100000;

        public static (string Hash, string Salt) HashPassword(string password)
        {
            byte[] saltBytes = new byte[SaltSize];
            using (var rng = RandomNumberGenerator.Create())
            {
                rng.GetBytes(saltBytes);
            }

            using (var pbkdf2 = new Rfc2898DeriveBytes(password, saltBytes, Iterations, HashAlgorithmName.SHA256))
            {
                byte[] hashBytes = pbkdf2.GetBytes(KeySize);
                return (Convert.ToBase64String(hashBytes), Convert.ToBase64String(saltBytes));
            }
        }

        public static bool VerifyPassword(string password, string storedHash, string storedSalt)
        {
            if (string.IsNullOrEmpty(password) || string.IsNullOrEmpty(storedHash) || string.IsNullOrEmpty(storedSalt))
                return false;

            byte[] saltBytes = Convert.FromBase64String(storedSalt);
            byte[] expectedHash = Convert.FromBase64String(storedHash);

            using (var pbkdf2 = new Rfc2898DeriveBytes(password, saltBytes, Iterations, HashAlgorithmName.SHA256))
            {
                byte[] actualHash = pbkdf2.GetBytes(expectedHash.Length);
                return FixedTimeEquals(actualHash, expectedHash);
            }
        }

        private static bool FixedTimeEquals(byte[] a, byte[] b)
        {
            if (a.Length != b.Length) return false;
            int diff = 0;
            for (int i = 0; i < a.Length; i++) diff |= a[i] ^ b[i];
            return diff == 0;
        }
    }

    public static class FormsAuthService
    {
        public static void SignIn(HttpResponseBase response, User user, string fullName, bool rememberMe)
        {
            string userData = $"{user.UserId}|{user.Role.RoleName}|{fullName}";
            DateTime now = DateTime.UtcNow;
            DateTime expires = rememberMe ? now.AddDays(7) : now.AddHours(8);

            var ticket = new FormsAuthenticationTicket(
                version: 1,
                name: user.Username,
                issueDate: now,
                expiration: expires,
                isPersistent: rememberMe,
                userData: userData,
                cookiePath: FormsAuthentication.FormsCookiePath);

            string encrypted = FormsAuthentication.Encrypt(ticket);
            var cookie = new HttpCookie(FormsAuthentication.FormsCookieName, encrypted)
            {
                HttpOnly = true,
                Secure = HttpContext.Current?.Request?.IsSecureConnection ?? false,
                SameSite = SameSiteMode.Lax,
                Path = FormsAuthentication.FormsCookiePath
            };

            if (rememberMe) cookie.Expires = expires;
            response.Cookies.Add(cookie);
        }

        public static void SignOut()
        {
            FormsAuthentication.SignOut();
        }
    }
}
