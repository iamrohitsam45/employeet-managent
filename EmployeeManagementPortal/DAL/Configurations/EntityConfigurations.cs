using System.Data.Entity.ModelConfiguration;
using EmployeeManagementPortal.Models;

namespace EmployeeManagementPortal.DAL.Configurations
{
    public class RoleConfiguration : EntityTypeConfiguration<Role>
    {
        public RoleConfiguration()
        {
            ToTable("Roles", "dbo");
            HasKey(r => r.RoleId);
            Property(r => r.RoleName).IsRequired().HasMaxLength(50);
            Property(r => r.Description).IsRequired().HasMaxLength(250);
        }
    }

    public class DepartmentConfiguration : EntityTypeConfiguration<Department>
    {
        public DepartmentConfiguration()
        {
            ToTable("Departments", "dbo");
            HasKey(d => d.DepartmentId);
            Property(d => d.DepartmentCode).IsRequired().HasMaxLength(16);
            Property(d => d.DepartmentName).IsRequired().HasMaxLength(100);
            Property(d => d.CostCenter).IsRequired().HasMaxLength(32);
        }
    }

    public class UserConfiguration : EntityTypeConfiguration<User>
    {
        public UserConfiguration()
        {
            ToTable("Users", "dbo");
            HasKey(u => u.UserId);
            Property(u => u.Username).IsRequired().HasMaxLength(64);
            Property(u => u.Email).IsRequired().HasMaxLength(160);
            HasRequired(u => u.Role)
                .WithMany(r => r.Users)
                .HasForeignKey(u => u.RoleId)
                .WillCascadeOnDelete(false);
        }
    }

    public class EmployeeConfiguration : EntityTypeConfiguration<Employee>
    {
        public EmployeeConfiguration()
        {
            ToTable("Employees", "dbo");
            HasKey(e => e.EmployeeId);
            Property(e => e.Salary).HasPrecision(12, 2);

            HasRequired(e => e.User)
                .WithOptional(u => u.Employee)
                .Map(m => m.MapKey("UserId"));

            HasRequired(e => e.Department)
                .WithMany(d => d.Employees)
                .HasForeignKey(e => e.DepartmentId)
                .WillCascadeOnDelete(false);

            HasOptional(e => e.Manager)
                .WithMany(m => m.DirectReports)
                .HasForeignKey(e => e.ManagerId)
                .WillCascadeOnDelete(false);
        }
    }

    public class EmployeeAddressConfiguration : EntityTypeConfiguration<EmployeeAddress>
    {
        public EmployeeAddressConfiguration()
        {
            ToTable("EmployeeAddresses", "dbo");
            HasKey(a => a.AddressId);
            HasRequired(a => a.Employee)
                .WithMany(e => e.Addresses)
                .HasForeignKey(a => a.EmployeeId)
                .WillCascadeOnDelete(true);
        }
    }

    public class ApprovalRequestConfiguration : EntityTypeConfiguration<ApprovalRequest>
    {
        public ApprovalRequestConfiguration()
        {
            ToTable("ApprovalRequests", "dbo");
            HasKey(r => r.RequestId);
            HasRequired(r => r.Employee)
                .WithMany(e => e.ApprovalRequests)
                .HasForeignKey(r => r.EmployeeId)
                .WillCascadeOnDelete(false);
        }
    }

    public class ApprovalActionConfiguration : EntityTypeConfiguration<ApprovalAction>
    {
        public ApprovalActionConfiguration()
        {
            ToTable("ApprovalActions", "dbo");
            HasKey(a => a.ActionId);
            HasRequired(a => a.ApprovalRequest)
                .WithMany(r => r.Actions)
                .HasForeignKey(a => a.RequestId)
                .WillCascadeOnDelete(true);

            HasRequired(a => a.ActorUser)
                .WithMany()
                .HasForeignKey(a => a.ActorUserId)
                .WillCascadeOnDelete(false);
        }
    }
}
