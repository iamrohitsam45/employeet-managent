using System;
using System.Linq;
using System.Net;
using System.Web.Mvc;
using EmployeeManagementPortal.Filters;
using EmployeeManagementPortal.Models;
using EmployeeManagementPortal.ViewModels;

namespace EmployeeManagementPortal.Controllers
{
    [RoleAuthorize("SuperAdmin", "HRAdmin", "Manager", "TeamLead", "Employee")]
    public class ApprovalsController : BasePortalController
    {
        [HttpGet]
        public ActionResult Index()
        {
            var requests = Repo.GetVisibleRequests(CurrentUserId, CurrentRole);
            ViewBag.NewRequest = new RequestCreateViewModel();
            return View(requests);
        }

        [HttpPost]
        [ValidateAntiForgeryToken]
        public ActionResult Create(RequestCreateViewModel model)
        {
            if (!ModelState.IsValid)
            {
                TempData["ErrorMessage"] = "Please complete all required request fields accurately.";
                return RedirectToAction("Index");
            }

            var emp = Repo.Context.Employees.FirstOrDefault(e => e.UserId == CurrentUserId);
            if (emp == null) return HttpNotFound("Employee profile not found.");

            // If employee has no manager, route directly to HR
            string initialStage = emp.ManagerId.HasValue ? "PendingManager" : "PendingHR";

            var req = new ApprovalRequest
            {
                EmployeeId = emp.EmployeeId,
                RequestType = model.RequestType,
                Title = model.Title.Trim(),
                Details = model.Details.Trim(),
                CurrentStage = initialStage,
                Status = "Pending",
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            };

            Repo.Context.ApprovalRequests.Add(req);
            Repo.Context.SaveChanges();

            Repo.Context.ApprovalActions.Add(new ApprovalAction
            {
                RequestId = req.RequestId,
                ActorUserId = CurrentUserId,
                Stage = "Submitted",
                Decision = "Submitted",
                Remarks = "Submitted via Employee Portal.",
                ActionAt = DateTime.UtcNow
            });
            Repo.Context.SaveChanges();

            TempData["SuccessMessage"] = $"Request #{req.RequestId} submitted to {initialStage}.";
            return RedirectToAction("Index");
        }

        [HttpPost]
        [ValidateAntiForgeryToken]
        public ActionResult Decide(ApprovalActionViewModel model)
        {
            if (!ModelState.IsValid)
            {
                if (Request.IsAjaxRequest())
                {
                    Response.StatusCode = (int)HttpStatusCode.BadRequest;
                    return Json(new { success = false, message = "Decision and reviewer remarks (min 3 chars) are required." });
                }
                TempData["ErrorMessage"] = "Reviewer remarks are required.";
                return RedirectToAction("Index");
            }

            try
            {
                Repo.ProcessApprovalStep(model.RequestId, CurrentUserId, CurrentRole, model.Decision, model.Remarks);
                if (Request.IsAjaxRequest())
                {
                    return Json(new { success = true, message = $"Request #{model.RequestId} marked {model.Decision}." });
                }
                TempData["SuccessMessage"] = $"Workflow action '{model.Decision}' recorded.";
            }
            catch (Exception ex)
            {
                if (Request.IsAjaxRequest())
                {
                    Response.StatusCode = (int)HttpStatusCode.Forbidden;
                    return Json(new { success = false, message = ex.Message });
                }
                TempData["ErrorMessage"] = ex.Message;
            }

            return RedirectToAction("Index");
        }
    }
}
