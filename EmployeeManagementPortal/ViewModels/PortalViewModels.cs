using System;
using System.Collections.Generic;
using System.ComponentModel.DataAnnotations;
using EmployeeManagementPortal.Models;

namespace EmployeeManagementPortal.ViewModels
{
    public class LoginViewModel
    {
        [Required(ErrorMessage = "Username or email is required.")]
        [StringLength(160)]
        [Display(Name = "Username or Email")]
        public string UsernameOrEmail { get; set; }

        [Required(ErrorMessage = "Password is required.")]
        [DataType(DataType.Password)]
        public string Password { get; set; }

        [Display(Name = "Keep me signed in")]
        public bool RememberMe { get; set; }

        public string ReturnUrl { get; set; }
    }

    public class EmployeeRowViewModel
    {
        public int EmployeeId { get; set; }
        public int UserId { get; set; }
        public string EmployeeCode { get; set; }
        public string FirstName { get; set; }
        public string LastName { get; set; }
        public string FullName => $"{FirstName} {LastName}";
        public string Username { get; set; }
        public string Email { get; set; }
        public string RoleName { get; set; }
        public string Phone { get; set; }
        public string JobTitle { get; set; }
        public int DepartmentId { get; set; }
        public string DepartmentCode { get; set; }
        public string DepartmentName { get; set; }
        public int? ManagerId { get; set; }
        public string ManagerName { get; set; }
        public DateTime HireDate { get; set; }
        public decimal Salary { get; set; }
        public string EmploymentStatus { get; set; }
        public bool IsActive { get; set; }
    }

    public class EmployeeFormViewModel : IValidatableObject
    {
        public int? EmployeeId { get; set; }

        [Required, StringLength(64, MinimumLength = 3)]
        [RegularExpression(@"^[a-zA-Z0-9._-]+$", ErrorMessage = "Invalid username characters.")]
        public string Username { get; set; }

        [Required, EmailAddress, StringLength(160)]
        public string Email { get; set; }

        [DataType(DataType.Password)]
        [StringLength(100, MinimumLength = 8, ErrorMessage = "Password must be at least 8 characters.")]
        public string InitialPassword { get; set; }

        [Required, Display(Name = "Role")]
        public int RoleId { get; set; }

        [Required, StringLength(20)]
        [RegularExpression(@"^EMP-\d{4,6}$", ErrorMessage = "Use format EMP-1001.")]
        public string EmployeeCode { get; set; }

        [Required, StringLength(80, MinimumLength = 2)]
        public string FirstName { get; set; }

        [Required, StringLength(80, MinimumLength = 2)]
        public string LastName { get; set; }

        [Required, Phone, StringLength(24)]
        public string Phone { get; set; }

        [Required, StringLength(100)]
        public string JobTitle { get; set; }

        [Required, Display(Name = "Department")]
        public int DepartmentId { get; set; }

        [Display(Name = "Manager")]
        public int? ManagerId { get; set; }

        [Required, DataType(DataType.Date)]
        public DateTime HireDate { get; set; } = DateTime.Today;

        [Required, Range(15000, 1000000, ErrorMessage = "Salary must be between 15,000 and 1,000,000.")]
        public decimal Salary { get; set; }

        [Required]
        public string EmploymentStatus { get; set; } = "Active";

        [Required, StringLength(160)]
        public string Street { get; set; }

        [Required, StringLength(80)]
        public string City { get; set; }

        [Required, StringLength(40)]
        public string StateCode { get; set; }

        [Required, StringLength(20)]
        public string PostalCode { get; set; }

        [Required, StringLength(60)]
        public string Country { get; set; } = "USA";

        public IEnumerable<Role> AvailableRoles { get; set; }
        public IEnumerable<Department> AvailableDepartments { get; set; }
        public IEnumerable<EmployeeRowViewModel> AvailableManagers { get; set; }

        public IEnumerable<ValidationResult> Validate(ValidationContext validationContext)
        {
            if ((!EmployeeId.HasValue || EmployeeId.Value == 0) && string.IsNullOrWhiteSpace(InitialPassword))
            {
                yield return new ValidationResult("Initial password is required when creating a new employee.", new[] { nameof(InitialPassword) });
            }
        }
    }

    public class RequestCreateViewModel
    {
        [Required]
        public string RequestType { get; set; }

        [Required, StringLength(140, MinimumLength = 5)]
        public string Title { get; set; }

        [Required, StringLength(1000, MinimumLength = 10)]
        public string Details { get; set; }
    }

    public class ApprovalActionViewModel
    {
        [Required]
        public int RequestId { get; set; }

        [Required]
        [RegularExpression("^(Approved|Rejected|Cancelled)$", ErrorMessage = "Decision must be Approved, Rejected, or Cancelled.")]
        public string Decision { get; set; }

        [Required(ErrorMessage = "Reviewer remarks are required for workflow auditing.")]
        [StringLength(500, MinimumLength = 3)]
        public string Remarks { get; set; }
    }

    public class DashboardSummaryViewModel
    {
        public string CurrentRole { get; set; }
        public string CurrentUserFullName { get; set; }
        public int ActiveEmployees { get; set; }
        public int ActiveDepartments { get; set; }
        public int TotalPendingRequests { get; set; }
        public int ActionableQueueCount { get; set; }
        public int MyPendingRequests { get; set; }
        public IList<ApprovalRequest> RecentRequests { get; set; } = new List<ApprovalRequest>();
    }
}
