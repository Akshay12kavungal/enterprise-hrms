from datetime import date
from decimal import Decimal
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient
from apps.employees.models import EmployeeDocument, HRRequest
from apps.leave_management.models import LeaveRequest, LeaveType
from apps.offboarding.models import Resignation
from apps.payroll.models import EmployeeSalary, PayrollRun, SalaryAdjustment, SalaryStructure
from config.security import sanitize_csv_cell
from apps.performance.models import (
    Goal,
    PerformanceCycle,
    PerformanceImprovementPlan,
    PerformanceReview,
)
from .conftest import auth_client


@pytest.mark.django_db
def test_unauthenticated_requests_are_rejected():
    client = APIClient()
    endpoints = [
        "/api/v1/auth/me/",
        "/api/v1/employees/",
        "/api/v1/payroll/employee-salaries/",
        "/api/v1/payroll/payslips/",
        "/api/v1/leave/requests/",
        "/api/v1/performance/reviews/",
        "/api/v1/reports/analytics/",
        "/api/v1/reports/export/employees/",
    ]
    for url in endpoints:
        assert client.get(url).status_code == 401, f"Expected 401 for {url}"


@pytest.mark.django_db
def test_user_me_read_only_security_fields(role_users):
    emp_user = role_users["employee"].user
    emp_user.must_change_password = True
    emp_user.two_factor_enabled = False
    emp_user.save(update_fields=["must_change_password", "two_factor_enabled"])

    res = auth_client(emp_user).patch(
        "/api/v1/auth/me/",
        {
            "must_change_password": False,
            "two_factor_enabled": True,
            "is_active": False,
            "role_codes": ["SUPER_ADMIN"],
        },
        format="json",
    )
    assert res.status_code == 200
    emp_user.refresh_from_db()
    assert emp_user.must_change_password is True
    assert emp_user.two_factor_enabled is False
    assert emp_user.is_active is True
    assert "SUPER_ADMIN" not in emp_user.role_codes


@pytest.mark.django_db
def test_employee_salary_write_and_delete_permissions(role_users):
    emp = role_users["employee"]
    peer = role_users["peer"]
    struct = SalaryStructure.objects.create(name="Sec Struct", code="SEC-STRUCT")
    salary = EmployeeSalary.objects.create(
        employee=emp,
        structure=struct,
        annual_ctc=Decimal("900000.00"),
        monthly_gross=Decimal("75000.00"),
        effective_from=date(2026, 1, 1),
    )

    # Employee cannot modify or delete own salary
    emp_client = auth_client(emp.user)
    assert emp_client.patch(
        f"/api/v1/payroll/employee-salaries/{salary.id}/",
        {"annual_ctc": "9999999.00"},
    ).status_code == 403
    assert emp_client.delete(f"/api/v1/payroll/employee-salaries/{salary.id}/").status_code == 403

    # Peer cannot view or delete another employee's salary
    peer_client = auth_client(peer.user)
    assert peer_client.get(f"/api/v1/payroll/employee-salaries/{salary.id}/").status_code == 404
    assert peer_client.delete(f"/api/v1/payroll/employee-salaries/{salary.id}/").status_code == 403

    # HR Admin cannot mutate salary records either (only Payroll/Super Admin)
    hr_client = auth_client(role_users["hr"].user)
    assert hr_client.patch(
        f"/api/v1/payroll/employee-salaries/{salary.id}/",
        {"annual_ctc": "1000000.00"},
    ).status_code == 403
    assert hr_client.delete(f"/api/v1/payroll/employee-salaries/{salary.id}/").status_code == 403

    # Payroll Admin can update
    payroll_client = auth_client(role_users["payroll"].user)
    assert payroll_client.patch(
        f"/api/v1/payroll/employee-salaries/{salary.id}/",
        {"annual_ctc": "950000.00"},
    ).status_code == 200


@pytest.mark.django_db
def test_performance_review_goal_and_pip_authorization(role_users):
    emp = role_users["employee"]
    mgr = role_users["manager"]
    peer = role_users["peer"]

    cycle = PerformanceCycle.objects.create(
        name="FY26 H1",
        start_date=date(2026, 1, 1),
        end_date=date(2026, 6, 30),
        status="ACTIVE",
    )
    review = PerformanceReview.objects.create(
        cycle=cycle,
        employee=emp,
        reviewer=mgr,
        status="SELF_PENDING",
    )
    goal = Goal.objects.create(
        employee=emp,
        cycle=cycle,
        title="Ship Security Audit",
        progress_percent=10,
    )
    pip = PerformanceImprovementPlan.objects.create(
        employee=emp,
        manager=mgr,
        reason="Missed milestones",
        start_date=date(2026, 2, 1),
        end_date=date(2026, 4, 1),
    )

    emp_client = auth_client(emp.user)
    # Employee cannot create/delete reviews, directly tamper with final_rating, or submit manager review
    assert emp_client.post(
        "/api/v1/performance/reviews/",
        {"cycle": cycle.id, "employee": emp.id},
    ).status_code == 403
    assert emp_client.delete(f"/api/v1/performance/reviews/{review.id}/").status_code == 403
    assert emp_client.patch(
        f"/api/v1/performance/reviews/{review.id}/",
        {"final_rating": "5.00", "promotion_recommended": True},
    ).status_code == 403
    assert emp_client.post(
        f"/api/v1/performance/reviews/{review.id}/submit-manager/",
        {"manager_rating": "5.00", "final_rating": "5.00"},
    ).status_code == 403

    # Employee cannot delete own PIP or update it
    assert emp_client.delete(f"/api/v1/performance/pips/{pip.id}/").status_code == 403
    assert emp_client.patch(f"/api/v1/performance/pips/{pip.id}/", {"status": "SUCCESSFUL"}).status_code == 403

    # Peer cannot modify employee's goal
    assert auth_client(peer.user).patch(
        f"/api/v1/performance/goals/{goal.id}/",
        {"progress_percent": 100},
    ).status_code == 404

    # Employee cannot delete own goal
    assert emp_client.delete(f"/api/v1/performance/goals/{goal.id}/").status_code == 403


@pytest.mark.django_db
def test_leave_and_resignation_workflow_bypass_blocked(role_users):
    emp = role_users["employee"]
    peer = role_users["peer"]

    lt = LeaveType.objects.create(name="Casual", code="CL-SEC", is_paid=True, allow_negative_balance=True)
    leave_req = LeaveRequest.objects.create(
        employee=emp,
        leave_type=lt,
        start_date=date(2026, 5, 10),
        end_date=date(2026, 5, 11),
        total_days=Decimal("2.00"),
        reason="Personal",
        status="PENDING",
    )
    resignation = Resignation.objects.create(
        employee=emp,
        resignation_date=date(2026, 5, 1),
        proposed_last_working_day=date(2026, 5, 31),
        reason="Career growth",
        status="SUBMITTED",
    )

    emp_client = auth_client(emp.user)
    # Direct PATCH/PUT/DELETE are disabled on both viewsets (405 Method Not Allowed)
    assert emp_client.patch(f"/api/v1/leave/requests/{leave_req.id}/", {"status": "APPROVED"}).status_code == 405
    assert emp_client.delete(f"/api/v1/leave/requests/{leave_req.id}/").status_code == 405
    assert emp_client.patch(
        f"/api/v1/offboarding/resignations/{resignation.id}/",
        {"status": "HR_APPROVED"},
    ).status_code == 405
    assert emp_client.delete(f"/api/v1/offboarding/resignations/{resignation.id}/").status_code == 405

    # Peer cannot approve or cancel another employee's leave
    peer_client = auth_client(peer.user)
    assert peer_client.post(f"/api/v1/leave/requests/{leave_req.id}/approve/").status_code in (403, 404)
    assert peer_client.post(f"/api/v1/leave/requests/{leave_req.id}/cancel/").status_code in (403, 404)


@pytest.mark.django_db
def test_document_verification_and_file_validation(role_users, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    emp = role_users["employee"]
    emp_client = auth_client(emp.user)

    # Disallowed extension rejected
    bad_file = SimpleUploadedFile("malware.exe", b"MZ...", content_type="application/octet-stream")
    res_bad = emp_client.post(
        f"/api/v1/employees/{emp.id}/documents/",
        {"title": "Bad File", "document_type": "OTHER", "file": bad_file},
        format="multipart",
    )
    assert res_bad.status_code == 400

    # Valid upload cannot self-verify
    good_file = SimpleUploadedFile("id_proof.txt", b"sample kyc", content_type="text/plain")
    res_ok = emp_client.post(
        f"/api/v1/employees/{emp.id}/documents/",
        {"title": "ID Proof", "document_type": "ID_PROOF", "file": good_file, "is_verified": True},
        format="multipart",
    )
    assert res_ok.status_code == 201
    doc = EmployeeDocument.objects.get(id=res_ok.data["id"])
    assert doc.is_verified is False

    # Employee cannot call verify endpoint
    assert emp_client.post(f"/api/v1/employees/{emp.id}/documents/{doc.id}/verify/").status_code == 403


@pytest.mark.django_db
def test_hr_request_employee_cannot_self_resolve(role_users):
    emp = role_users["employee"]
    emp_client = auth_client(emp.user)

    create_res = emp_client.post(
        "/api/v1/employees/requests/",
        {
            "title": "Laptop issue",
            "category": "IT_ACCESS",
            "priority": "HIGH",
            "description": "Screen flickering",
            "status": "RESOLVED",
            "resolution_notes": "Fake resolved",
        },
        format="json",
    )
    assert create_res.status_code == 201
    ticket = HRRequest.objects.get(id=create_res.data["id"])
    assert ticket.status != "RESOLVED"
    assert ticket.resolution_notes == ""

    patch_res = emp_client.patch(
        f"/api/v1/employees/requests/{ticket.id}/",
        {"status": "RESOLVED", "resolution_notes": "Self closed"},
        format="json",
    )
    assert patch_res.status_code == 200
    ticket.refresh_from_db()
    assert ticket.status != "RESOLVED"
    assert ticket.resolution_notes == ""


@pytest.mark.django_db
def test_report_exports_scoped_by_role_and_hierarchy(role_users):
    mgr = role_users["manager"]
    emp = role_users["employee"]  # reports to mgr
    peer = role_users["peer"]  # does NOT report to mgr

    lt = LeaveType.objects.create(name="Sick", code="SL-SEC", is_paid=True, allow_negative_balance=True)
    LeaveRequest.objects.create(
        employee=emp,
        leave_type=lt,
        start_date=date(2026, 6, 1),
        end_date=date(2026, 6, 1),
        total_days=Decimal("1.00"),
        reason="Reportee leave",
        status="APPROVED",
    )
    LeaveRequest.objects.create(
        employee=peer,
        leave_type=lt,
        start_date=date(2026, 6, 2),
        end_date=date(2026, 6, 2),
        total_days=Decimal("1.00"),
        reason="Peer leave",
        status="APPROVED",
    )

    mgr_client = auth_client(mgr.user)
    # Manager cannot export payroll or company-wide assets
    assert mgr_client.get("/api/v1/reports/export/payroll/").status_code == 403
    assert mgr_client.get("/api/v1/reports/export/assets/").status_code == 403

    # Employee cannot export reports at all
    assert auth_client(emp.user).get("/api/v1/reports/export/employees/").status_code == 403
    assert auth_client(emp.user).get("/api/v1/leave/export/").status_code == 403

    # Manager employee export contains direct report, NOT unrelated peer
    emp_export = mgr_client.get("/api/v1/reports/export/employees/")
    assert emp_export.status_code == 200
    emp_csv = emp_export.content.decode("utf-8")
    assert emp.work_email in emp_csv
    assert peer.work_email not in emp_csv

    # Manager leave export contains direct report, NOT unrelated peer
    leave_export = mgr_client.get("/api/v1/leave/export/?year=2026")
    assert leave_export.status_code == 200
    leave_csv = leave_export.content.decode("utf-8")
    assert emp.employee_id in leave_csv
    assert peer.employee_id not in leave_csv


@pytest.mark.django_db
def test_csv_formula_injection_sanitized(role_users):
    assert sanitize_csv_cell("=SUM(A1:A2)") == "'=SUM(A1:A2)"
    assert sanitize_csv_cell("+cmd|' /C calc'!A0") == "'+cmd|' /C calc'!A0"
    assert sanitize_csv_cell("-10+20") == "'-10+20"
    assert sanitize_csv_cell("@SUM(1,2)") == "'@SUM(1,2)"
    assert sanitize_csv_cell("  =1+1") == "'  =1+1"
    assert sanitize_csv_cell(42.5) == 42.5
    assert sanitize_csv_cell("Normal Name") == "Normal Name"

    emp = role_users["employee"]
    emp.first_name = "=HYPERLINK(\"http://evil.example\")"
    emp.save(update_fields=["first_name"])
    export_res = auth_client(role_users["hr"].user).get("/api/v1/reports/export/employees/")
    assert export_res.status_code == 200
    body = export_res.content.decode("utf-8")
    assert "'=HYPERLINK" in body


@pytest.mark.django_db
def test_resignation_letters_require_hr_approval(role_users):
    emp = role_users["employee"]
    resignation = Resignation.objects.create(
        employee=emp,
        resignation_date=date(2026, 7, 1),
        proposed_last_working_day=date(2026, 7, 31),
        reason="Moving on",
        status="SUBMITTED",
    )
    emp_client = auth_client(emp.user)
    # Blocked before HR approval
    assert emp_client.get(f"/api/v1/offboarding/resignations/{resignation.id}/letters/").status_code == 400

    resignation.status = "HR_APPROVED"
    resignation.save(update_fields=["status"])
    ok = emp_client.get(f"/api/v1/offboarding/resignations/{resignation.id}/letters/")
    assert ok.status_code == 200
    assert "relieving_letter" in ok.data


@pytest.mark.django_db
def test_locked_payroll_run_and_adjustment_guards(role_users):
    emp = role_users["employee"]
    payroll_client = auth_client(role_users["payroll"].user)

    run = PayrollRun.objects.create(month=8, year=2026, status="LOCKED")
    assert payroll_client.patch(f"/api/v1/payroll/runs/{run.id}/", {"title": "Tampered"}).status_code == 400
    assert payroll_client.delete(f"/api/v1/payroll/runs/{run.id}/").status_code == 400

    adj = SalaryAdjustment.objects.create(
        employee=emp,
        adjustment_type="BONUS",
        title="Spot Award",
        amount=Decimal("2500.00"),
        payroll_month=8,
        payroll_year=2026,
        status="PENDING",
    )
    assert payroll_client.post(f"/api/v1/payroll/adjustments/{adj.id}/approve/").status_code == 200
    # Second approval rejected because status is no longer PENDING
    assert payroll_client.post(f"/api/v1/payroll/adjustments/{adj.id}/approve/").status_code == 400

