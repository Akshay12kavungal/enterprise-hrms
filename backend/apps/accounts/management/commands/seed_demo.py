from datetime import date, time, timedelta
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from apps.accounts.models import Role, User
from apps.accounts.services import ensure_default_roles_and_permissions
from apps.assets.models import Asset, AssetAssignment
from apps.attendance.models import AttendanceRecord
from apps.employees.models import Employee, EmployeeSensitiveProfile, HRRequest
from apps.employees.services import create_employee_with_account
from apps.leave_management.models import LeaveBalance, LeavePolicy, LeaveRequest, LeaveType
from apps.notifications.models import Notification
from apps.onboarding.services import create_default_onboarding_checklist
from apps.organization.models import (
    Announcement,
    CompanySettings,
    Department,
    Designation,
    Holiday,
    Shift,
    WorkLocation,
)
from apps.payroll.models import (
    EmployeeSalary,
    PayrollRun,
    SalaryComponent,
    SalaryStructure,
    StatutoryRuleConfig,
)
from apps.payroll.services import approve_payroll_run, lock_payroll_run, process_payroll_run
from apps.performance.models import Goal, PerformanceCycle, PerformanceReview
from apps.projects.models import Project, ProjectAssignment
from apps.recruitment.models import Candidate, Interview, JobOpening
from apps.timesheets.models import Timesheet


class Command(BaseCommand):
    help = "Seed realistic IT company demo data (roles, employees, policies, payroll, projects, etc.)"

    @transaction.atomic
    def handle(self, *args, **options):
        if Employee.objects.exists():
            self.stdout.write(self.style.WARNING("Demo data already exists. Skipping seed."))
            return

        ensure_default_roles_and_permissions()
        today = timezone.localdate()

        CompanySettings.objects.update_or_create(
            pk=1,
            defaults={
                "company_name": "Acme Tech Solutions Pvt. Ltd.",
                "legal_name": "Acme Tech Solutions Private Limited",
                "company_code": "ACME",
                "employee_id_prefix": "EMP",
                "employee_id_padding": 4,
                "email": "hr@acmetech.io",
                "website": "https://acmetech.io",
                "address": "Tower B, Bagmane Constellation Business Park, Outer Ring Road, Bengaluru 560037",
                "working_days": [0, 1, 2, 3, 4],
                "weekly_off_days": [5, 6],
                "default_notice_period_days": 60,
            },
        )

        # Locations & Shifts
        blr, _ = WorkLocation.objects.get_or_create(
            code="BLR-HQ",
            defaults={"name": "Bengaluru HQ", "city": "Bengaluru", "state": "Karnataka", "is_head_office": True},
        )
        hyd, _ = WorkLocation.objects.get_or_create(
            code="HYD-DC",
            defaults={"name": "Hyderabad Delivery Center", "city": "Hyderabad", "state": "Telangana"},
        )
        general_shift, _ = Shift.objects.get_or_create(
            code="GEN",
            defaults={
                "name": "General Shift (IST)",
                "start_time": time(9, 30),
                "end_time": time(18, 30),
                "grace_period_minutes": 15,
                "is_default": True,
            },
        )
        uk_shift, _ = Shift.objects.get_or_create(
            code="UK-OVL",
            defaults={"name": "UK Overlap Shift", "start_time": time(13, 30), "end_time": time(22, 30), "grace_period_minutes": 15},
        )

        # Departments & Designations
        eng, _ = Department.objects.get_or_create(code="ENG", defaults={"name": "Engineering"})
        hr_dept, _ = Department.objects.get_or_create(code="HR", defaults={"name": "People & Culture"})
        fin_dept, _ = Department.objects.get_or_create(code="FIN", defaults={"name": "Finance & Payroll"})
        prod_dept, _ = Department.objects.get_or_create(code="PROD", defaults={"name": "Product & Design"})

        cto_desig, _ = Designation.objects.get_or_create(code="CTO", defaults={"title": "Chief Technology Officer", "level": 8, "department": eng})
        em_desig, _ = Designation.objects.get_or_create(code="EM", defaults={"title": "Engineering Manager", "level": 6, "department": eng})
        sse_desig, _ = Designation.objects.get_or_create(code="SSE", defaults={"title": "Senior Software Engineer", "level": 4, "department": eng})
        se_desig, _ = Designation.objects.get_or_create(code="SE", defaults={"title": "Software Engineer", "level": 3, "department": eng})
        hrm_desig, _ = Designation.objects.get_or_create(code="HRM", defaults={"title": "HR Manager", "level": 5, "department": hr_dept})
        pm_desig, _ = Designation.objects.get_or_create(code="PRM", defaults={"title": "Payroll Manager", "level": 5, "department": fin_dept})
        pd_desig, _ = Designation.objects.get_or_create(code="PD", defaults={"title": "Product Designer", "level": 4, "department": prod_dept})

        # Holidays
        for h_name, h_date in [
            ("Republic Day", date(today.year, 1, 26)),
            ("Independence Day", date(today.year, 8, 15)),
            ("Gandhi Jayanti", date(today.year, 10, 2)),
            ("Diwali", date(today.year, 11, 1)),
            ("Christmas Day", date(today.year, 12, 25)),
        ]:
            Holiday.objects.get_or_create(name=h_name, date=h_date, defaults={"holiday_type": "PUBLIC"})

        # Seed core employees for every role (password: Demo@1234)
        demo_pw = "Demo@1234"
        super_emp = create_employee_with_account(
            validated_data={
                "employee_id": "EMP-0001",
                "first_name": "Arjun",
                "last_name": "Mehta",
                "work_email": "admin@acmetech.io",
                "phone": "+91-9845011001",
                "department": eng,
                "designation": cto_desig,
                "work_location": blr,
                "shift": general_shift,
                "joining_date": date(2022, 1, 10),
                "date_of_birth": date(1986, today.month, 14),
            },
            initial_password=demo_pw,
            role_codes=[Role.SUPER_ADMIN, Role.EMPLOYEE],
        )
        hr_emp = create_employee_with_account(
            validated_data={
                "employee_id": "EMP-0002",
                "first_name": "Priya",
                "last_name": "Nair",
                "work_email": "hr@acmetech.io",
                "phone": "+91-9845011002",
                "department": hr_dept,
                "designation": hrm_desig,
                "reporting_manager": super_emp,
                "work_location": blr,
                "shift": general_shift,
                "joining_date": date(2022, 4, 4),
                "date_of_birth": date(1990, today.month, 22),
            },
            initial_password=demo_pw,
            role_codes=[Role.HR_ADMIN, Role.EMPLOYEE],
        )
        payroll_emp = create_employee_with_account(
            validated_data={
                "employee_id": "EMP-0003",
                "first_name": "Rohan",
                "last_name": "Kulkarni",
                "work_email": "payroll@acmetech.io",
                "phone": "+91-9845011003",
                "department": fin_dept,
                "designation": pm_desig,
                "reporting_manager": super_emp,
                "work_location": blr,
                "shift": general_shift,
                "joining_date": date(2022, 6, 15),
            },
            initial_password=demo_pw,
            role_codes=[Role.PAYROLL_ADMIN, Role.EMPLOYEE],
        )
        mgr_emp = create_employee_with_account(
            validated_data={
                "employee_id": "EMP-0004",
                "first_name": "Kavita",
                "last_name": "Sharma",
                "work_email": "manager@acmetech.io",
                "phone": "+91-9845011004",
                "department": eng,
                "designation": em_desig,
                "reporting_manager": super_emp,
                "work_location": blr,
                "shift": general_shift,
                "joining_date": date(2023, 2, 1),
            },
            initial_password=demo_pw,
            role_codes=[Role.MANAGER, Role.EMPLOYEE],
        )
        dev1 = create_employee_with_account(
            validated_data={
                "employee_id": "EMP-0005",
                "first_name": "Siddharth",
                "last_name": "Rao",
                "work_email": "employee@acmetech.io",
                "phone": "+91-9845011005",
                "department": eng,
                "designation": sse_desig,
                "reporting_manager": mgr_emp,
                "work_location": blr,
                "shift": general_shift,
                "joining_date": date(2024, 3, 18),
                "skills": ["Python", "Django", "React", "PostgreSQL"],
            },
            initial_password=demo_pw,
            role_codes=[Role.EMPLOYEE],
        )
        dev2 = create_employee_with_account(
            validated_data={
                "employee_id": "EMP-0006",
                "first_name": "Ananya",
                "last_name": "Iyer",
                "work_email": "ananya@acmetech.io",
                "phone": "+91-9845011006",
                "department": eng,
                "designation": se_desig,
                "reporting_manager": mgr_emp,
                "work_location": hyd,
                "shift": uk_shift,
                "joining_date": today - timedelta(days=12),
                "status": "PROBATION",
            },
            initial_password=demo_pw,
            role_codes=[Role.EMPLOYEE],
        )
        designer = create_employee_with_account(
            validated_data={
                "employee_id": "EMP-0007",
                "first_name": "Vikram",
                "last_name": "Desai",
                "work_email": "vikram@acmetech.io",
                "phone": "+91-9845011007",
                "department": prod_dept,
                "designation": pd_desig,
                "reporting_manager": super_emp,
                "work_location": blr,
                "shift": general_shift,
                "joining_date": date(2023, 9, 1),
            },
            initial_password=demo_pw,
            role_codes=[Role.EMPLOYEE],
        )

        all_emps = [super_emp, hr_emp, payroll_emp, mgr_emp, dev1, dev2, designer]
        eng.head = super_emp
        eng.save()
        hr_dept.head = hr_emp
        hr_dept.save()
        fin_dept.head = payroll_emp
        fin_dept.save()

        # Clear must_change_password on demo accounts for smooth demo login
        User.objects.update(must_change_password=False)

        # Sensitive KYC/Bank info
        EmployeeSensitiveProfile.objects.filter(employee=dev1).update(
            bank_name="HDFC Bank",
            bank_account_number="50100234998120",
            ifsc_code="HDFC0000412",
            pan_number="ABCDE1234F",
            uan_number="101234567890",
            tax_regime="NEW",
        )

        # Leave Types, Policies & Balances
        cl, _ = LeaveType.objects.get_or_create(code="CL", defaults={"name": "Casual Leave", "is_paid": True, "color": "#4f46e5"})
        sl, _ = LeaveType.objects.get_or_create(code="SL", defaults={"name": "Sick Leave", "is_paid": True, "color": "#0ea5e9"})
        el, _ = LeaveType.objects.get_or_create(code="EL", defaults={"name": "Earned Leave", "is_paid": True, "color": "#10b981"})
        ul, _ = LeaveType.objects.get_or_create(code="UL", defaults={"name": "Unpaid Leave (LOP)", "is_paid": False, "allow_negative_balance": True, "color": "#64748b"})

        LeavePolicy.objects.get_or_create(leave_type=cl, name="Standard CL Policy", defaults={"annual_quota": Decimal("12.00"), "accrual_frequency": "ANNUAL"})
        LeavePolicy.objects.get_or_create(leave_type=sl, name="Standard SL Policy", defaults={"annual_quota": Decimal("10.00"), "accrual_frequency": "ANNUAL"})
        LeavePolicy.objects.get_or_create(leave_type=el, name="Standard EL Policy", defaults={"annual_quota": Decimal("15.00"), "accrual_frequency": "MONTHLY", "accrual_amount": Decimal("1.25"), "max_carry_forward": Decimal("15.00")})

        for emp in all_emps:
            LeaveBalance.objects.get_or_create(employee=emp, leave_type=cl, year=today.year, defaults={"allocated": Decimal("12.00")})
            LeaveBalance.objects.get_or_create(employee=emp, leave_type=sl, year=today.year, defaults={"allocated": Decimal("10.00")})
            LeaveBalance.objects.get_or_create(employee=emp, leave_type=el, year=today.year, defaults={"allocated": Decimal("15.00"), "carried_forward": Decimal("3.00")})

        # Sample Attendance & Leave Request
        for emp in all_emps[:5]:
            AttendanceRecord.objects.get_or_create(
                employee=emp,
                date=today,
                defaults={
                    "shift": general_shift,
                    "work_mode": "OFFICE" if emp != dev1 else "WFH",
                    "check_in": timezone.now().replace(hour=9, minute=35, second=0, microsecond=0),
                    "working_hours": Decimal("8.50"),
                    "status": "WFH" if emp == dev1 else "PRESENT",
                },
            )
        LeaveRequest.objects.create(
            employee=dev1,
            leave_type=cl,
            start_date=today + timedelta(days=5),
            end_date=today + timedelta(days=6),
            total_days=Decimal("2.00"),
            reason="Family function out of town",
            status="PENDING",
        )

        # Configurable India-Ready Statutory Rules (Zero hardcoded rates!)
        fy_start = date(2025, 4, 1)
        StatutoryRuleConfig.objects.create(
            name="EPF Statutory Rule (12% capped at 15,000)",
            rule_type="EPF",
            effective_from=fy_start,
            config={"employee_rate": "0.12", "employer_rate": "0.12", "wage_ceiling": "15000.00", "restrict_to_ceiling": True},
        )
        StatutoryRuleConfig.objects.create(
            name="ESI Statutory Rule (0.75% / 3.25% up to 21,000)",
            rule_type="ESI",
            effective_from=fy_start,
            config={"employee_rate": "0.0075", "employer_rate": "0.0325", "gross_ceiling": "21000.00"},
        )
        StatutoryRuleConfig.objects.create(
            name="Karnataka Professional Tax Slabs",
            rule_type="PROFESSIONAL_TAX",
            effective_from=fy_start,
            config={"slabs": [{"min": 0, "max": 24999.99, "tax": 0}, {"min": 25000, "max": None, "tax": 200}]},
        )
        StatutoryRuleConfig.objects.create(
            name="India New Tax Regime Slabs",
            rule_type="TDS_NEW_REGIME",
            effective_from=fy_start,
            config={
                "standard_deduction": "75000",
                "rebate_upto": "1200000",
                "cess_rate": "0.04",
                "slabs": [
                    {"upto": 400000, "rate": "0.00"},
                    {"upto": 800000, "rate": "0.05"},
                    {"upto": 1200000, "rate": "0.10"},
                    {"upto": 1600000, "rate": "0.15"},
                    {"upto": 2000000, "rate": "0.20"},
                    {"upto": 2400000, "rate": "0.25"},
                    {"upto": None, "rate": "0.30"},
                ],
            },
        )
        StatutoryRuleConfig.objects.create(
            name="India Old Tax Regime Slabs",
            rule_type="TDS_OLD_REGIME",
            effective_from=fy_start,
            config={
                "standard_deduction": "50000",
                "rebate_upto": "500000",
                "cess_rate": "0.04",
                "slabs": [
                    {"upto": 250000, "rate": "0.00"},
                    {"upto": 500000, "rate": "0.05"},
                    {"upto": 1000000, "rate": "0.20"},
                    {"upto": None, "rate": "0.30"},
                ],
            },
        )
        StatutoryRuleConfig.objects.create(
            name="Payment of Gratuity Formula (15/26)",
            rule_type="GRATUITY",
            effective_from=fy_start,
            config={"rate_numerator": 15, "rate_denominator": 26, "eligibility_years": 5},
        )

        # Salary Structure & Employee Salaries
        it_struct = SalaryStructure.objects.create(
            name="Standard IT Compensation Structure",
            code="IT-STD",
            description="40% Basic, 50% of Basic as HRA, Special Allowance balancing component",
        )
        SalaryComponent.objects.create(structure=it_struct, name="Basic Salary", code="BASIC", component_type="EARNING", calculation_type="PERCENT_OF_CTC", value=Decimal("40.00"), display_order=1)
        SalaryComponent.objects.create(structure=it_struct, name="House Rent Allowance (HRA)", code="HRA", component_type="EARNING", calculation_type="PERCENT_OF_BASIC", value=Decimal("50.00"), display_order=2)
        SalaryComponent.objects.create(structure=it_struct, name="Special Allowance", code="SPECIAL", component_type="EARNING", calculation_type="PERCENT_OF_CTC", value=Decimal("32.00"), display_order=3)
        SalaryComponent.objects.create(structure=it_struct, name="Conveyance & Medical", code="CONV", component_type="EARNING", calculation_type="PERCENT_OF_CTC", value=Decimal("8.00"), display_order=4)

        ctc_map = {
            super_emp: Decimal("4200000.00"),
            hr_emp: Decimal("1800000.00"),
            payroll_emp: Decimal("1600000.00"),
            mgr_emp: Decimal("2800000.00"),
            dev1: Decimal("1500000.00"),
            dev2: Decimal("900000.00"),
            designer: Decimal("1400000.00"),
        }
        for emp, ctc in ctc_map.items():
            EmployeeSalary.objects.create(
                employee=emp,
                structure=it_struct,
                annual_ctc=ctc,
                monthly_gross=(ctc / Decimal("12")).quantize(Decimal("0.01")),
                effective_from=date(today.year, 1, 1),
                revision_reason="Initial Compensation Setup",
            )

        # Process & lock previous month payroll for instant realistic history & payslips
        prev_month_date = today.replace(day=1) - timedelta(days=1)
        run = PayrollRun.objects.create(month=prev_month_date.month, year=prev_month_date.year)
        process_payroll_run(run, actor=payroll_emp.user)
        approve_payroll_run(run, actor=payroll_emp.user)
        lock_payroll_run(run, actor=payroll_emp.user)

        # Recruitment & Onboarding
        job1 = JobOpening.objects.create(
            title="Senior Backend Engineer (Python/Django)",
            code="JOB-101",
            department=eng,
            designation=sse_desig,
            work_location=blr,
            hiring_manager=mgr_emp,
            positions_count=2,
            budget_min_ctc=Decimal("1600000"),
            budget_max_ctc=Decimal("2400000"),
            skills_required=["Python", "Django", "PostgreSQL", "Redis"],
        )
        cand1 = Candidate.objects.create(
            job_opening=job1,
            first_name="Neha",
            last_name="Verma",
            email="neha.verma@example.com",
            phone="+91-9811122334",
            current_company="CloudScale India",
            experience_years=Decimal("5.5"),
            expected_ctc=Decimal("2100000"),
            stage="INTERVIEW",
        )
        Interview.objects.create(
            candidate=cand1,
            round_name="Technical Architecture Round",
            interviewer=mgr_emp,
            scheduled_at=timezone.now() + timedelta(days=2),
        )
        create_default_onboarding_checklist(dev2, actor=hr_emp.user)

        # Performance Cycle, Goals & Reviews
        cycle = PerformanceCycle.objects.create(
            name=f"Annual Appraisal FY {today.year}-{str(today.year + 1)[-2:]}",
            start_date=date(today.year, 4, 1),
            end_date=date(today.year + 1, 3, 31),
            status="ACTIVE",
        )
        Goal.objects.create(
            employee=dev1,
            cycle=cycle,
            title="Migrate Core Payment Microservice to Async Workers",
            kpi_metric="99.95% SLA & <150ms p95 latency",
            weightage=Decimal("50.00"),
            progress_percent=75,
        )
        PerformanceReview.objects.create(
            cycle=cycle,
            employee=dev1,
            reviewer=mgr_emp,
            status="SELF_PENDING",
        )

        # Assets
        laptop1 = Asset.objects.create(
            asset_tag="AST-MBP-001",
            name='MacBook Pro 14" M3 Pro',
            category="LAPTOP",
            brand="Apple",
            model_name="MacBook Pro 14",
            serial_number="C02X1234ACME",
            purchase_date=date(2024, 1, 15),
            purchase_cost=Decimal("199000.00"),
            location=blr,
            status="ASSIGNED",
        )
        Asset.objects.create(
            asset_tag="AST-MON-002",
            name='Dell UltraSharp 27" 4K',
            category="MONITOR",
            brand="Dell",
            model_name="U2723QE",
            serial_number="DL27U9981",
            purchase_date=date(2024, 2, 10),
            purchase_cost=Decimal("52000.00"),
            location=blr,
            status="AVAILABLE",
        )
        AssetAssignment.objects.create(
            asset=laptop1,
            employee=dev1,
            assigned_date=date(2024, 3, 18),
            assigned_by=hr_emp.user,
        )

        # Projects & Timesheets
        proj = Project.objects.create(
            code="PRJ-FINTECH",
            name="FinCore Banking Platform",
            client_name="FinCore Global",
            department=eng,
            manager=mgr_emp,
            start_date=date(2025, 1, 1),
            is_billable=True,
        )
        ProjectAssignment.objects.create(
            project=proj, employee=dev1, role_in_project="Lead Backend Engineer", start_date=date(2025, 1, 1)
        )
        Timesheet.objects.create(
            employee=dev1,
            project=proj,
            date=today,
            hours=Decimal("8.00"),
            is_billable=True,
            task_summary="Implemented reconciliation API & unit test coverage",
            status="SUBMITTED",
        )

        # Announcements, HR Request & Notifications
        Announcement.objects.create(
            title="Annual Appraisal Cycle Kickoff & Goal Setting",
            content="Please submit your quarterly OKRs and self-assessments before the end of this month.",
            category="POLICY",
            is_pinned=True,
            created_by=hr_emp.user,
        )
        HRRequest.objects.create(
            employee=dev1,
            title="Address Proof Letter for Rental Agreement",
            category="DOCUMENTS",
            priority="MEDIUM",
            description="Need signed employment verification letter with current address.",
        )
        Notification.objects.create(
            recipient=dev1.user,
            title="Payslip Published",
            message=f"Your payslip for {prev_month_date.strftime('%B %Y')} is now available for download.",
            level="SUCCESS",
            link="/payroll/payslips",
        )

        self.stdout.write(self.style.SUCCESS("Successfully seeded Acme Tech Solutions HRMS demo data."))
