using System.Data.Entity;
using System.Data.Entity.ModelConfiguration.Conventions;
using EmployeeManagementPortal.DAL.Configurations;
using EmployeeManagementPortal.Models;

namespace EmployeeManagementPortal.DAL
{
    public class PortalDbContext : DbContext
    {
        public PortalDbContext() : base("name=PortalConnection")
        {
            Configuration.LazyLoadingEnabled = false;
            Configuration.ProxyCreationEnabled = false;
        }

        public DbSet<Role> Roles { get; set; }
        public DbSet<Department> Departments { get; set; }
        public DbSet<User> Users { get; set; }
        public DbSet<Employee> Employees { get; set; }
        public DbSet<EmployeeAddress> EmployeeAddresses { get; set; }
        public DbSet<ApprovalRequest> ApprovalRequests { get; set; }
        public DbSet<ApprovalAction> ApprovalActions { get; set; }

        protected override void OnModelCreating(DbModelBuilder modelBuilder)
        {
            modelBuilder.Conventions.Remove<PluralizingTableNameConvention>();

            modelBuilder.Configurations.Add(new RoleConfiguration());
            modelBuilder.Configurations.Add(new DepartmentConfiguration());
            modelBuilder.Configurations.Add(new UserConfiguration());
            modelBuilder.Configurations.Add(new EmployeeConfiguration());
            modelBuilder.Configurations.Add(new EmployeeAddressConfiguration());
            modelBuilder.Configurations.Add(new ApprovalRequestConfiguration());
            modelBuilder.Configurations.Add(new ApprovalActionConfiguration());

            base.OnModelCreating(modelBuilder);
        }
    }
}
