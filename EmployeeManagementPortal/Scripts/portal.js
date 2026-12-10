(function ($) {
    "use strict";

    // Attach Anti-Forgery token header for all jQuery AJAX POST calls
    function getAntiForgeryToken() {
        return $('input[name="__RequestVerificationToken"]').first().val() || "";
    }

    function debounce(fn, delayMs) {
        var timer = null;
        return function () {
            var context = this;
            var args = arguments;
            clearTimeout(timer);
            timer = setTimeout(function () {
                fn.apply(context, args);
            }, delayMs);
        };
    }

    function escapeHtml(text) {
        return $("<div>").text(text == null ? "" : String(text)).html();
    }

    function showToast(message, isError) {
        var $container = $("#portal-toast-container");
        if (!$container.length) return;
        var alertClass = isError ? "alert-danger" : "alert-success";
        var $toast = $('<div class="alert ' + alertClass + ' alert-dismissible fade show shadow-sm" role="alert">')
            .text(message)
            .append('<button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="Close"></button>');
        $container.empty().append($toast);
    }

    // Live AJAX Employee Directory Filter & Search
    function initEmployeeDirectoryFilter() {
        var $tableBody = $("#employee-table-body");
        if (!$tableBody.length) return;

        var fetchEmployees = function () {
            var deptId = $("#filter-department").val();
            var search = $("#filter-search").val();
            var endpoint = $tableBody.data("endpoint");
            var canEdit = $tableBody.data("can-edit") === true || $tableBody.data("can-edit") === "true";

            $.ajax({
                url: endpoint,
                method: "GET",
                data: { departmentId: deptId || "", search: search || "" },
                headers: { "X-Requested-With": "XMLHttpRequest" }
            }).done(function (res) {
                if (!res || !res.success) return;
                renderEmployeeRows($tableBody, res.employees || [], canEdit);
            }).fail(function () {
                showToast("Unable to refresh employee directory.", true);
            });
        };

        $("#filter-search").on("input", debounce(fetchEmployees, 250));
        $("#filter-department").on("change", fetchEmployees);
    }

    function renderEmployeeRows($tbody, rows, canEdit) {
        $tbody.empty();
        if (!rows.length) {
            $tbody.append('<tr><td colspan="7" class="text-center text-muted py-4">No employee records match your role scope and filters.</td></tr>');
            return;
        }

        rows.forEach(function (emp) {
            var actionHtml = canEdit
                ? '<a class="btn btn-sm btn-outline-primary btn-touch" href="/Employees/Edit/' + emp.EmployeeId + '">Edit</a>'
                : '<span class="text-muted small">Read-only</span>';

            var statusBadge = emp.EmploymentStatus === "Active"
                ? '<span class="badge bg-success-subtle text-success">Active</span>'
                : '<span class="badge bg-warning-subtle text-warning">' + escapeHtml(emp.EmploymentStatus) + '</span>';

            var html = [
                "<tr>",
                '<td data-label="Code" class="fw-semibold">' + escapeHtml(emp.EmployeeCode) + "</td>",
                '<td data-label="Employee"><div>' + escapeHtml(emp.FirstName + " " + emp.LastName) + '</div><div class="small text-muted">' + escapeHtml(emp.Email) + "</div></td>",
                '<td data-label="Title">' + escapeHtml(emp.JobTitle) + "</td>",
                '<td data-label="Department">' + escapeHtml(emp.DepartmentName) + "</td>",
                '<td data-label="Role"><span class="role-pill role-' + escapeHtml(emp.RoleName) + '">' + escapeHtml(emp.RoleName) + "</span></td>",
                '<td data-label="Status">' + statusBadge + "</td>",
                '<td data-label="Action" class="text-md-end">' + actionHtml + "</td>",
                "</tr>"
            ].join("");
            $tbody.append(html);
        });
    }

    // Approval Decision Modal Handler (AJAX + CSRF token)
    function initApprovalModal() {
        var modalEl = document.getElementById("approvalDecisionModal");
        if (!modalEl) return;

        var modal = bootstrap.Modal.getOrCreateInstance(modalEl);

        $(document).on("click", ".js-open-decision", function () {
            var $btn = $(this);
            $("#decision-request-id").val($btn.data("request-id"));
            $("#decision-type").val($btn.data("decision"));
            $("#decision-modal-title").text($btn.data("decision") + " Request #" + $btn.data("request-id"));
            $("#decision-request-summary").text($btn.data("title"));
            $("#decision-remarks").val("").removeClass("is-invalid");
            modal.show();
        });

        $("#approval-decision-form").on("submit", function (e) {
            e.preventDefault();
            var remarks = $.trim($("#decision-remarks").val());
            if (remarks.length < 3) {
                $("#decision-remarks").addClass("is-invalid");
                return;
            }

            var $form = $(this);
            $.ajax({
                url: $form.attr("action"),
                method: "POST",
                headers: { "X-Requested-With": "XMLHttpRequest" },
                data: {
                    __RequestVerificationToken: getAntiForgeryToken(),
                    RequestId: $("#decision-request-id").val(),
                    Decision: $("#decision-type").val(),
                    Remarks: remarks
                }
            }).done(function (res) {
                modal.hide();
                if (res && res.success) {
                    window.location.reload();
                } else {
                    showToast((res && res.message) || "Decision failed.", true);
                }
            }).fail(function (xhr) {
                modal.hide();
                var msg = (xhr.responseJSON && xhr.responseJSON.message) || "Authorization or validation error.";
                showToast(msg, true);
            });
        });
    }

    // Client-side Bootstrap validation feedback (mirrors server DataAnnotations)
    function initValidationFeedback() {
        $("form.needs-validation").on("submit", function (e) {
            if (!this.checkValidity()) {
                e.preventDefault();
                e.stopPropagation();
            }
            $(this).addClass("was-validated");
        });
    }

    $(function () {
        initEmployeeDirectoryFilter();
        initApprovalModal();
        initValidationFeedback();
    });
})(jQuery);
