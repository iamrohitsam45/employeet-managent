using System;
using System.Collections.Generic;
using System.ComponentModel.DataAnnotations;

namespace EmployeeManagementPortal.Models
{
    public enum PortalRole
    {
        Employee = 1,
        TeamLead = 2,
        Manager = 3,
        HRAdmin = 4,
        SuperAdmin = 5
    }

    public class Role
    {
        public int RoleId { get; set; }

        [Required, StringLength(50)]
        public string RoleName { get; set; }

        [Required, StringLength(250)]
        public string Description { get; set; }

        [Range(1, 5)]
        public int HierarchyLevel { get; set; }

        public virtual ICollection<User> Users { get; set; } = new HashSet<User>();
    }

    public class Department
    {
        public int DepartmentId { get; set; }

        [Required, StringLength(16)]
        public string DepartmentCode { get; set; }

        [Required, StringLength(100)]
        public string DepartmentName { get; set; }

        [Required, StringLength(32)]
        public string CostCenter { get; set; }

        public bool IsActive { get; set; } = true;

        public virtual ICollection<Employee> Employees { get; set; } = new HashSet<Employee>();
    }

    public class User
    {
        public int UserId { get; set; }

        [Required, StringLength(64, MinimumLength = 3)]
        [RegularExpression(@"^[a-zA-Z0-9._-]+$", ErrorMessage = "Username may contain only letters, digits, dots, underscores, or hyphens.")]
        public string Username { get; set; }

        [Required, EmailAddress, StringLength(160)]
        public string Email { get; set; }

        [Required, StringLength(256)]
        public string PasswordHash { get; set; }

        [Required, StringLength(128)]
        public string PasswordSalt { get; set; }

        public int RoleId { get; set; }
        public bool IsActive { get; set; } = true;
        public DateTime? LastLoginAt { get; set; }
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public virtual Role Role { get; set; }
        public virtual Employee Employee { get; set; }
    }

    public class Employee : IValidatableObject
    {
        public int EmployeeId { get; set; }
        public int UserId { get; set; }

        [Required, StringLength(20)]
        [RegularExpression(@"^EMP-\d{4,6}$", ErrorMessage = "Employee code must match EMP-XXXX format.")]
        public string EmployeeCode { get; set; }

        [Required, StringLength(80, MinimumLength = 2)]
        public string FirstName { get; set; }

        [Required, StringLength(80, MinimumLength = 2)]
        public string LastName { get; set; }

        [Required, Phone, StringLength(24)]
        public string Phone { get; set; }

        [Required, StringLength(100)]
        public string JobTitle { get; set; }

        [Required]
        public int DepartmentId { get; set; }

        public int? ManagerId { get; set; }

        [Required, DataType(DataType.Date)]
        public DateTime HireDate { get; set; }

        [Range(0, 10000000)]
        public decimal Salary { get; set; }

        [Required, StringLength(24)]
        public string EmploymentStatus { get; set; } = "Active";

        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        public virtual User User { get; set; }
        public virtual Department Department { get; set; }
        public virtual Employee Manager { get; set; }
        public virtual ICollection<Employee> DirectReports { get; set; } = new HashSet<Employee>();
        public virtual ICollection<EmployeeAddress> Addresses { get; set; } = new HashSet<EmployeeAddress>();
        public virtual ICollection<ApprovalRequest> ApprovalRequests { get; set; } = new HashSet<ApprovalRequest>();

        public IEnumerable<ValidationResult> Validate(ValidationContext validationContext)
        {
            if (ManagerId.HasValue && ManagerId.Value == EmployeeId && EmployeeId > 0)
            {
                yield return new ValidationResult("An employee cannot be assigned as their own manager.", new[] { nameof(ManagerId) });
            }

            if (HireDate > DateTime.UtcNow.Date.AddDays(30))
            {
                yield return new ValidationResult("Hire date cannot be more than 30 days in the future.", new[] { nameof(HireDate) });
            }
        }
    }

    public class EmployeeAddress
    {
        public int AddressId { get; set; }
        public int EmployeeId { get; set; }

        [Required, StringLength(20)]
        public string AddressType { get; set; } = "Primary";

        [Required, StringLength(160)]
        public string Street { get; set; }

        [Required, StringLength(80)]
        public string City { get; set; }

        [Required, StringLength(40)]
        public string StateCode { get; set; }

        [Required, StringLength(20)]
        [RegularExpression(@"^[A-Za-z0-9\- ]{3,12}$", ErrorMessage = "Enter a valid postal code.")]
        public string PostalCode { get; set; }

        [Required, StringLength(60)]
        public string Country { get; set; } = "USA";

        public virtual Employee Employee { get; set; }
    }

    public class ApprovalRequest
    {
        public int RequestId { get; set; }
        public int EmployeeId { get; set; }

        [Required, StringLength(32)]
        public string RequestType { get; set; }

        [Required, StringLength(140, MinimumLength = 5)]
        public string Title { get; set; }

        [Required, StringLength(1000, MinimumLength = 10)]
        public string Details { get; set; }

        public string PayloadJson { get; set; }

        [Required, StringLength(32)]
        public string CurrentStage { get; set; } = "PendingManager";

        [Required, StringLength(24)]
        public string Status { get; set; } = "Pending";

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        public virtual Employee Employee { get; set; }
        public virtual ICollection<ApprovalAction> Actions { get; set; } = new HashSet<ApprovalAction>();
    }

    public class ApprovalAction
    {
        public int ActionId { get; set; }
        public int RequestId { get; set; }
        public int ActorUserId { get; set; }

        [Required, StringLength(32)]
        public string Stage { get; set; }

        [Required, StringLength(24)]
        public string Decision { get; set; }

        [StringLength(500)]
        public string Remarks { get; set; }

        public DateTime ActionAt { get; set; } = DateTime.UtcNow;

        public virtual ApprovalRequest ApprovalRequest { get; set; }
        public virtual User ActorUser { get; set; }
    }
}
