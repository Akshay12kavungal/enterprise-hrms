from datetime import date
from decimal import Decimal
import pytest
from apps.attendance.models import AttendanceRecord
from apps.leave_management.models import LeaveRequest, LeaveType
from apps.payroll.models import (
    EmployeeSalary,
    PayrollItem,
    PayrollRun,
    Payslip,
    SalaryAdjustment,
    SalaryComponent,
    SalaryStructure,
    StatutoryRuleConfig,
)
from apps.payroll.services import process_payroll_run
from .conftest import auth_client


@pytest.mark.django_db
def test_configurable_india_payroll_engine_and_workflow(role_users):
    emp = role_users["employee"]
    payroll_user = role_users["payroll"].user
    hr_user = role_users["hr"].user

    # Configure dynamic effective-date statutory rules (not hardcoded!)
    eff = date(2026, 1, 1)
    StatutoryRuleConfig.objects.create(
        name="EPF 12%",
        rule_type="EPF",
        effective_from=eff,
        config={"employee_rate": "0.12", "employer_rate": "0.12", "wage_ceiling": "15000", "restrict_to_ceiling": True},
    )
    StatutoryRuleConfig.objects.create(
        name="PT Slab",
        rule_type="PROFESSIONAL_TAX",
        effective_from=eff,
        config={"slabs": [{"min": 0, "max": 20000, "tax": 0}, {"min": 20000.01, "max": None, "tax": 200}]},
    )
    StatutoryRuleConfig.objects.create(
        name="TDS New",
        rule_type="TDS_NEW_REGIME",
        effective_from=eff,
        config={"standard_deduction": "75000", "rebate_upto": "1200000", "cess_rate": "0.04", "slabs": [{"upto": 400000, "rate": "0"}, {"upto": None, "rate": "0.10"}]},
    )
    StatutoryRuleConfig.objects.create(
        name="Gratuity",
        rule_type="GRATUITY",
        effective_from=eff,
        config={"rate_numerator": 15, "rate_denominator": 26},
    )

    struct = SalaryStructure.objects.create(name="IT Standard", code="IT-TEST")
    SalaryComponent.objects.create(structure=struct, name="Basic", code="BASIC", component_type="EARNING", calculation_type="PERCENT_OF_CTC", value=Decimal("50.00"))
    SalaryComponent.objects.create(structure=struct, name="HRA", code="HRA", component_type="EARNING", calculation_type="PERCENT_OF_BASIC", value=Decimal("50.00"))
    SalaryComponent.objects.create(structure=struct, name="Special", code="SPECIAL", component_type="EARNING", calculation_type="PERCENT_OF_CTC", value=Decimal("25.00"))

    # Annual CTC = 1,200,000 -> Monthly = 100,000 (Basic=50,000, HRA=25,000, Special=25,000)
    EmployeeSalary.objects.create(
        employee=emp,
        structure=struct,
        annual_ctc=Decimal("1200000.00"),
        monthly_gross=Decimal("100000.00"),
        effective_from=date(2026, 1, 1),
    )

    # Add 3 days LOP in April 2026 (30-day month -> 27 payable days)
    ul = LeaveType.objects.create(name="Unpaid", code="UL", is_paid=False, allow_negative_balance=True, requires_approval=False)
    LeaveRequest.objects.create(
        employee=emp, leave_type=ul, start_date=date(2026, 4, 6), end_date=date(2026, 4, 8), total_days=Decimal("3.00"), reason="LOP", status="APPROVED"
    )
    # Also add an approved bonus adjustment of 5000
    SalaryAdjustment.objects.create(
        employee=emp, adjustment_type="BONUS", title="Spot Bonus", amount=Decimal("5000.00"), payroll_month=4, payroll_year=2026, status="APPROVED"
    )

    # Employee & HR cannot process payroll; Payroll Admin can
    run = PayrollRun.objects.create(month=4, year=2026)
    assert auth_client(emp.user).post(f"/api/v1/payroll/runs/{run.id}/process/").status_code == 403
    assert auth_client(hr_user).post(f"/api/v1/payroll/runs/{run.id}/process/").status_code == 403

    p_client = auth_client(payroll_user)
    proc_res = p_client.post(f"/api/v1/payroll/runs/{run.id}/process/")
    assert proc_res.status_code == 200
    assert proc_res.data["status"] == "PROCESSED"

    item = PayrollItem.objects.get(payroll_run=run, employee=emp)
    assert item.lop_days == Decimal("3.00")
    assert item.payable_days == Decimal("27.00")
    # 90,000 prorated + 5,000 bonus = 95,000 gross
    assert item.gross_earnings == Decimal("95000.00")
    # EPF capped at 15,000 * 12% = 1,800
    assert item.epf_employee == Decimal("1800.00")
    assert item.professional_tax == Decimal("200.00")

    # Approve -> Lock -> Payslip published & PDF downloadable
    assert p_client.post(f"/api/v1/payroll/runs/{run.id}/approve/").status_code == 200
    assert p_client.post(f"/api/v1/payroll/runs/{run.id}/lock/").status_code == 200

    # Locked run cannot be re-processed without reopen
    assert p_client.post(f"/api/v1/payroll/runs/{run.id}/process/").status_code == 400

    payslip = Payslip.objects.get(payroll_item=item)
    assert payslip.is_published is True

    # Employee downloads own payslip PDF; peer cannot
    pdf_res = auth_client(emp.user).get(f"/api/v1/payroll/payslips/{payslip.id}/pdf/")
    assert pdf_res.status_code == 200
    assert pdf_res["Content-Type"] == "application/pdf"
    assert auth_client(role_users["peer"].user).get(f"/api/v1/payroll/payslips/{payslip.id}/pdf/").status_code == 404

    # Controlled reopen requires reason
    assert p_client.post(f"/api/v1/payroll/runs/{run.id}/reopen/", {"reason": ""}).status_code == 400
    assert p_client.post(f"/api/v1/payroll/runs/{run.id}/reopen/", {"reason": "Tax declaration update"}).status_code == 200
