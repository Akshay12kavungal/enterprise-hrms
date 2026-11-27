import csv
import io
from datetime import timedelta
from django.db.models import Avg, Count, Sum
from django.http import HttpResponse
from django.utils import timezone
from openpyxl import Workbook
from rest_framework import views
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from apps.accounts.permissions import (
    ROLE_HR_ADMIN,
    ROLE_MANAGER,
    ROLE_PAYROLL_ADMIN,
    ROLE_SUPER_ADMIN,
    get_employee_for_user,
)
from apps.assets.models import Asset
from apps.attendance.models import AttendanceCorrectionRequest, AttendanceRecord
from apps.employees.models import Employee, HRRequest
from apps.leave_management.models import LeaveBalance, LeaveRequest
from apps.organization.models import Announcement, Department, Holiday
from apps.payroll.models import PayrollRun, Payslip
from apps.performance.models import PerformanceReview
from apps.recruitment.models import Candidate, JobOpening
from apps.timesheets.models import Timesheet


class DashboardSummaryView(views.APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        today = timezone.localdate()
        emp = get_employee_for_user(user)
        roles = sorted(user.role_codes)

        payload = {
            "roles": roles,
            "today": today.isoformat(),
            "announcements": list(
                Announcement.objects.values("id", "title", "content", "category", "is_pinned", "published_at")[:5]
            ),
            "upcoming_holidays": list(
                Holiday.objects.filter(date__gte=today, is_active=True)
                .order_by("date")
                .values("id", "name", "date", "holiday_type")[:5]
            ),
        }

        # HR / Super Admin Dashboard block
        if user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN):
            active_emps = Employee.objects.filter(status__in=["ACTIVE", "PROBATION", "NOTICE_PERIOD"])
            total_employees = active_emps.count()
            new_joiners = active_emps.filter(joining_date__gte=today - timedelta(days=30)).count()
            on_leave_today = LeaveRequest.objects.filter(
                status="APPROVED", start_date__lte=today, end_date__gte=today
            ).count()
            present_today = AttendanceRecord.objects.filter(
                date=today, status__in=["PRESENT", "WFH", "HALF_DAY"]
            ).count()
            attendance_pct = round((present_today / total_employees) * 100, 1) if total_employees else 0.0
            pending_hr_approvals = (
                LeaveRequest.objects.filter(status="PENDING").count()
                + AttendanceCorrectionRequest.objects.filter(status="PENDING").count()
                + HRRequest.objects.filter(status__in=["OPEN", "IN_PROGRESS"]).count()
            )
            dept_dist = list(
                Department.objects.annotate(
                    count=Count("employees", filter=models_q_active())
                ).values("name", "count")
            )
            birthdays = [
                {
                    "id": e.id,
                    "name": e.full_name,
                    "date": e.date_of_birth.isoformat(),
                    "department": e.department.name if e.department else "",
                }
                for e in active_emps.exclude(date_of_birth__isnull=True)
                if e.date_of_birth.month == today.month
            ][:6]

            anniversaries = [
                {
                    "id": e.id,
                    "name": e.full_name,
                    "joining_date": e.joining_date.isoformat(),
                    "years": today.year - e.joining_date.year,
                }
                for e in active_emps
                if e.joining_date.month == today.month and e.joining_date.year < today.year
            ][:6]

            # Monthly joining vs exit trends (last 6 months)
            trends = []
            for offset in range(5, -1, -1):
                m_date = (today.replace(day=1) - timedelta(days=offset * 28)).replace(day=1)
                joined = Employee.objects.filter(
                    joining_date__year=m_date.year, joining_date__month=m_date.month
                ).count()
                exited = Employee.objects.filter(
                    exit_date__year=m_date.year, exit_date__month=m_date.month
                ).count()
                trends.append({
                    "month": m_date.strftime("%b %Y"),
                    "joined": joined,
                    "exited": exited,
                })

            payload["hr_dashboard"] = {
                "total_employees": total_employees,
                "new_joiners": new_joiners,
                "on_leave_today": on_leave_today,
                "attendance_percentage": attendance_pct,
                "pending_approvals": pending_hr_approvals,
                "department_distribution": dept_dist,
                "upcoming_birthdays": birthdays,
                "work_anniversaries": anniversaries,
                "hiring_exit_trends": trends,
            }

        # Manager Dashboard block
        if user.has_role(ROLE_MANAGER) and emp:
            team = Employee.objects.filter(
                reporting_manager=emp, status__in=["ACTIVE", "PROBATION", "NOTICE_PERIOD"]
            )
            team_ids = list(team.values_list("id", flat=True))
            team_present = AttendanceRecord.objects.filter(
                employee_id__in=team_ids, date=today, status__in=["PRESENT", "WFH", "HALF_DAY"]
            ).count()
            pending_team_leaves = LeaveRequest.objects.filter(
                employee_id__in=team_ids, status="PENDING"
            ).count()
            pending_team_corrections = AttendanceCorrectionRequest.objects.filter(
                employee_id__in=team_ids, status="PENDING"
            ).count()
            pending_team_timesheets = Timesheet.objects.filter(
                employee_id__in=team_ids, status="SUBMITTED"
            ).count()
            team_leaves_upcoming = list(
                LeaveRequest.objects.filter(
                    employee_id__in=team_ids, status="APPROVED", end_date__gte=today
                )
                .select_related("employee", "leave_type")
                .values(
                    "id",
                    "employee__first_name",
                    "employee__last_name",
                    "leave_type__code",
                    "start_date",
                    "end_date",
                    "total_days",
                )[:8]
            )
            review_stats = list(
                PerformanceReview.objects.filter(employee_id__in=team_ids)
                .values("status")
                .annotate(count=Count("id"))
            )
            payload["manager_dashboard"] = {
                "team_size": len(team_ids),
                "team_present_today": team_present,
                "pending_approvals": pending_team_leaves + pending_team_corrections + pending_team_timesheets,
                "pending_leaves": pending_team_leaves,
                "pending_corrections": pending_team_corrections,
                "pending_timesheets": pending_team_timesheets,
                "team_leave_calendar": team_leaves_upcoming,
                "review_status": review_stats,
            }

        # Payroll Dashboard block
        if user.has_role(ROLE_SUPER_ADMIN, ROLE_PAYROLL_ADMIN):
            latest_run = PayrollRun.objects.order_by("-year", "-month").first()
            history = list(
                PayrollRun.objects.order_by("-year", "-month").values(
                    "id", "month", "year", "title", "status", "total_gross", "total_deductions", "total_net", "employee_count"
                )[:6]
            )
            payload["payroll_dashboard"] = {
                "latest_run": {
                    "id": latest_run.id,
                    "title": latest_run.title,
                    "status": latest_run.status,
                    "total_gross": float(latest_run.total_gross),
                    "total_deductions": float(latest_run.total_deductions),
                    "total_net": float(latest_run.total_net),
                    "employee_count": latest_run.employee_count,
                }
                if latest_run
                else None,
                "pending_approvals": PayrollRun.objects.filter(status="PROCESSED").count(),
                "history": history,
            }

        # Employee Self-Service Dashboard block
        if emp:
            month_records = AttendanceRecord.objects.filter(
                employee=emp, date__year=today.year, date__month=today.month
            )
            today_att = month_records.filter(date=today).first()
            balances = list(
                LeaveBalance.objects.filter(employee=emp, year=today.year)
                .select_related("leave_type")
                .values("leave_type__name", "leave_type__code", "allocated", "carried_forward", "used", "pending")
            )
            for b in balances:
                b["available"] = float(b["allocated"] + b["carried_forward"] - b["used"] - b["pending"])
            recent_payslips = list(
                Payslip.objects.filter(employee=emp, is_published=True)
                .order_by("-year", "-month")
                .values("id", "payslip_number", "month", "year", "payroll_item__net_pay")[:4]
            )
            pending_requests = (
                LeaveRequest.objects.filter(employee=emp, status="PENDING").count()
                + HRRequest.objects.filter(employee=emp, status__in=["OPEN", "IN_PROGRESS"]).count()
            )
            payload["employee_dashboard"] = {
                "employee_id": emp.id,
                "employee_code": emp.employee_id,
                "today_attendance": {
                    "checked_in": bool(today_att and today_att.check_in),
                    "checked_out": bool(today_att and today_att.check_out),
                    "status": today_att.status if today_att else None,
                    "work_mode": today_att.work_mode if today_att else None,
                    "check_in": today_att.check_in.isoformat() if (today_att and today_att.check_in) else None,
                    "check_out": today_att.check_out.isoformat() if (today_att and today_att.check_out) else None,
                },
                "monthly_attendance_summary": {
                    "present": month_records.filter(status__in=["PRESENT", "WFH"]).count(),
                    "late": month_records.filter(is_late=True).count(),
                    "avg_hours": float(month_records.aggregate(avg=Avg("working_hours"))["avg"] or 0),
                },
                "leave_balances": balances,
                "recent_payslips": recent_payslips,
                "pending_requests": pending_requests,
            }

        return Response(payload)


def models_q_active():
    from django.db.models import Q

    return Q(employees__status__in=["ACTIVE", "PROBATION", "NOTICE_PERIOD"])


class AnalyticsReportView(views.APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not request.user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_PAYROLL_ADMIN, ROLE_MANAGER):
            self.permission_denied(request)

        today = timezone.localdate()
        dept_counts = list(
            Department.objects.annotate(employees=Count("employees")).values("name", "employees")
        )
        attendance_breakdown = list(
            AttendanceRecord.objects.filter(date__year=today.year, date__month=today.month)
            .values("status")
            .annotate(count=Count("id"))
        )
        leave_utilization = list(
            LeaveRequest.objects.filter(status="APPROVED", start_date__year=today.year)
            .values("leave_type__name", "leave_type__code")
            .annotate(days=Sum("total_days"), requests=Count("id"))
        )
        payroll_summaries = list(
            PayrollRun.objects.order_by("-year", "-month").values(
                "title", "month", "year", "status", "total_gross", "total_deductions", "total_net", "employee_count"
            )[:12]
        )
        recruitment_pipeline = list(
            Candidate.objects.values("stage").annotate(count=Count("id"))
        )
        open_jobs_count = JobOpening.objects.filter(status="OPEN").count()
        performance_status = list(
            PerformanceReview.objects.values("status").annotate(count=Count("id"))
        )
        asset_status = list(
            Asset.objects.values("status").annotate(count=Count("id"))
        )
        timesheet_summary = list(
            Timesheet.objects.filter(status="APPROVED")
            .values("project__name", "is_billable")
            .annotate(total_hours=Sum("hours"))
        )

        return Response(
            {
                "department_distribution": dept_counts,
                "attendance_breakdown": attendance_breakdown,
                "leave_utilization": leave_utilization,
                "payroll_summaries": payroll_summaries,
                "recruitment_pipeline": recruitment_pipeline,
                "open_jobs_count": open_jobs_count,
                "performance_status": performance_status,
                "asset_status": asset_status,
                "timesheet_utilization": timesheet_summary,
            }
        )


class ReportExportView(views.APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "sensitive_export"

    def get(self, request, report_type: str):
        if not request.user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_PAYROLL_ADMIN, ROLE_MANAGER):
            self.permission_denied(request)

        fmt = request.query_params.get("format", "csv").lower()
        headers, rows = self._build_dataset(report_type)

        if fmt == "xlsx":
            wb = Workbook()
            ws = wb.active
            ws.title = report_type.capitalize()[:30]
            ws.append(headers)
            for row in rows:
                ws.append(row)
            buf = io.BytesIO()
            wb.save(buf)
            response = HttpResponse(
                buf.getvalue(),
                content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
            response["Content-Disposition"] = f'attachment; filename="{report_type}_report.xlsx"'
            return response

        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = f'attachment; filename="{report_type}_report.csv"'
        writer = csv.writer(response)
        writer.writerow(headers)
        for row in rows:
            writer.writerow(row)
        return response

    def _build_dataset(self, report_type: str):
        if report_type == "employees":
            headers = ["Employee ID", "Name", "Email", "Department", "Designation", "Location", "Type", "Status", "Joining Date"]
            rows = [
                [
                    e.employee_id,
                    e.full_name,
                    e.work_email,
                    e.department.name if e.department else "",
                    e.designation.title if e.designation else "",
                    e.work_location.name if e.work_location else "",
                    e.employment_type,
                    e.status,
                    e.joining_date.isoformat(),
                ]
                for e in Employee.objects.select_related("department", "designation", "work_location").all()
            ]
            return headers, rows

        if report_type == "payroll":
            headers = ["Run", "Status", "Employees", "Gross (INR)", "Deductions (INR)", "Net Pay (INR)"]
            rows = [
                [r.title, r.status, r.employee_count, float(r.total_gross), float(r.total_deductions), float(r.total_net)]
                for r in PayrollRun.objects.all()
            ]
            return headers, rows

        if report_type == "assets":
            headers = ["Asset Tag", "Name", "Category", "Serial Number", "Status", "Condition", "Assigned To"]
            rows = []
            for a in Asset.objects.prefetch_related("assignments__employee").all():
                active = a.assignments.filter(status="ASSIGNED").first()
                rows.append([
                    a.asset_tag,
                    a.name,
                    a.category,
                    a.serial_number,
                    a.status,
                    a.condition,
                    active.employee.full_name if active else "",
                ])
            return headers, rows

        if report_type == "timesheets":
            headers = ["Date", "Employee", "Project", "Hours", "Billable", "Status", "Summary"]
            rows = [
                [
                    t.date.isoformat(),
                    t.employee.full_name,
                    t.project.name,
                    float(t.hours),
                    "Yes" if t.is_billable else "No",
                    t.status,
                    t.task_summary,
                ]
                for t in Timesheet.objects.select_related("employee", "project").all()
            ]
            return headers, rows

        # Default leave utilization
        headers = ["Employee ID", "Employee", "Leave Type", "Start Date", "End Date", "Days", "Status"]
        rows = [
            [
                lr.employee.employee_id,
                lr.employee.full_name,
                lr.leave_type.code,
                lr.start_date.isoformat(),
                lr.end_date.isoformat(),
                float(lr.total_days),
                lr.status,
            ]
            for lr in LeaveRequest.objects.select_related("employee", "leave_type").all()
        ]
        return headers, rows
