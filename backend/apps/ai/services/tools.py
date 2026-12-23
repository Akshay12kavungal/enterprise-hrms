from datetime import date, timedelta
from decimal import Decimal
from django.db.models import Avg, Count, Q, Sum
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from apps.accounts.permissions import (
    ROLE_HR_ADMIN,
    ROLE_MANAGER,
    ROLE_PAYROLL_ADMIN,
    ROLE_SUPER_ADMIN,
    get_employee_for_user,
)
from apps.attendance.models import AttendanceRecord
from apps.audit.services import log_audit_event
from apps.employees.models import Employee
from apps.leave_management.models import LeaveBalance, LeavePolicy, LeaveRequest, LeaveType
from apps.leave_management.services import apply_for_leave, calculate_leave_days, get_or_initialize_balance
from apps.organization.models import CompanySettings, Department, Holiday
from apps.payroll.models import PayrollRun, Payslip
from .rag import retrieve_relevant_chunks
from .security import redact_sensitive_fields


def _require_employee(user) -> Employee:
    emp = get_employee_for_user(user)
    if not emp:
        raise ValidationError("No employee profile is linked to your account.")
    return emp


def _to_float(val) -> float:
    if val is None:
        return 0.0
    if isinstance(val, Decimal):
        return float(val)
    return float(val)


def _month_bounds(year: int, month: int) -> tuple[date, date]:
    start = date(year, month, 1)
    if month == 12:
        end = date(year + 1, 1, 1) - timedelta(days=1)
    else:
        end = date(year, month + 1, 1) - timedelta(days=1)
    return start, end


# ---------------------------------------------------------------------------
# Employee Self-Service Tools
# ---------------------------------------------------------------------------

def _fmt_time(val) -> str:
    if isinstance(val, str):
        return val[:5]
    return val.strftime("%H:%M")


def tool_get_employee_profile(user, args: dict) -> dict:
    emp = _require_employee(user)
    data = {
        "employee_id": emp.employee_id,
        "full_name": emp.full_name,
        "work_email": emp.work_email,
        "department": emp.department.name if emp.department else None,
        "designation": emp.designation.title if emp.designation else None,
        "reporting_manager": (
            f"{emp.reporting_manager.full_name} ({emp.reporting_manager.employee_id})"
            if emp.reporting_manager
            else None
        ),
        "work_location": f"{emp.work_location.name}, {emp.work_location.city}" if emp.work_location else None,
        "shift": (
            f"{emp.shift.name} ({_fmt_time(emp.shift.start_time)}-{_fmt_time(emp.shift.end_time)})"
            if emp.shift
            else None
        ),
        "employment_type": emp.employment_type,
        "status": emp.status,
        "joining_date": emp.joining_date.isoformat(),
        "probation_end_date": emp.probation_end_date.isoformat() if emp.probation_end_date else None,
        "notice_period_days": emp.notice_period_days,
    }
    return {"data": redact_sensitive_fields(data)}


def tool_get_leave_balance(user, args: dict) -> dict:
    emp = _require_employee(user)
    year = int(args.get("year") or timezone.localdate().year)
    leave_types = LeaveType.objects.filter(is_active=True).order_by("name")
    balances = []
    for lt in leave_types:
        bal = LeaveBalance.objects.filter(employee=emp, leave_type=lt, year=year).first()
        if not bal:
            bal = get_or_initialize_balance(emp, lt, year)
        balances.append({
            "leave_type": lt.name,
            "code": lt.code,
            "is_paid": lt.is_paid,
            "allocated": _to_float(bal.allocated),
            "carried_forward": _to_float(bal.carried_forward),
            "used": _to_float(bal.used),
            "pending": _to_float(bal.pending),
            "lapsed": _to_float(bal.lapsed),
            "available": _to_float(bal.available),
        })
    chart_data = {
        "type": "bar",
        "title": f"Leave Balance ({year})",
        "xKey": "code",
        "series": [
            {"key": "available", "name": "Available", "color": "#4f46e5"},
            {"key": "used", "name": "Used", "color": "#94a3b8"},
        ],
        "data": balances,
    }
    return {"data": {"year": year, "balances": balances}, "chart_data": chart_data}


def tool_get_leave_history(user, args: dict) -> dict:
    emp = _require_employee(user)
    status_filter = (args.get("status") or "").upper().strip()
    qs = LeaveRequest.objects.filter(employee=emp).select_related("leave_type", "reviewed_by")
    if status_filter in {"PENDING", "APPROVED", "REJECTED", "CANCELLED"}:
        qs = qs.filter(status=status_filter)
    limit = min(int(args.get("limit") or 10), 25)
    rows = []
    for lr in qs[:limit]:
        rows.append({
            "id": lr.id,
            "leave_type": lr.leave_type.name,
            "code": lr.leave_type.code,
            "start_date": lr.start_date.isoformat(),
            "end_date": lr.end_date.isoformat(),
            "total_days": _to_float(lr.total_days),
            "status": lr.status,
            "reason": lr.reason,
            "review_notes": lr.review_notes,
            "reviewed_by": lr.reviewed_by.full_name if lr.reviewed_by else None,
            "reviewed_at": lr.reviewed_at.isoformat() if lr.reviewed_at else None,
        })
    return {"data": {"requests": rows, "count": len(rows)}}


def tool_get_leave_types_and_policies(user, args: dict) -> dict:
    items = []
    for lt in LeaveType.objects.filter(is_active=True).prefetch_related("policies"):
        policy = lt.policies.filter(is_active=True).first()
        items.append({
            "name": lt.name,
            "code": lt.code,
            "description": lt.description,
            "is_paid": lt.is_paid,
            "requires_approval": lt.requires_approval,
            "allow_half_day": lt.allow_half_day,
            "max_consecutive_days": lt.max_consecutive_days,
            "policy": (
                {
                    "name": policy.name,
                    "annual_quota": _to_float(policy.annual_quota),
                    "accrual_frequency": policy.accrual_frequency,
                    "accrual_amount": _to_float(policy.accrual_amount),
                    "max_carry_forward": _to_float(policy.max_carry_forward),
                    "applicable_after_days": policy.applicable_after_days,
                }
                if policy
                else None
            ),
        })
    return {"data": {"leave_types": items}}


def tool_prepare_leave_request(user, args: dict) -> dict:
    """
    Validate a leave request against existing HRMS policy rules and return a
    structured confirmation card. NEVER writes to LeaveRequest directly.
    """
    emp = _require_employee(user)
    leave_code = (args.get("leave_type_code") or "").upper().strip()
    start_str = args.get("start_date") or ""
    end_str = args.get("end_date") or start_str
    is_half_day = bool(args.get("is_half_day", False))
    half_day_session = (args.get("half_day_session") or "").upper().strip()
    reason = (args.get("reason") or "Personal leave").strip()

    if not leave_code or not start_str:
        return {
            "data": {
                "ready": False,
                "error": "Please specify leave type (e.g., CL, SL, EL) and start/end dates (YYYY-MM-DD).",
            }
        }

    lt = LeaveType.objects.filter(
        Q(code__iexact=leave_code) | Q(name__icontains=leave_code), is_active=True
    ).first()
    if not lt:
        return {"data": {"ready": False, "error": f"Leave type '{leave_code}' was not found."}}

    try:
        start_date = date.fromisoformat(start_str)
        end_date = date.fromisoformat(end_str)
        total_days = calculate_leave_days(emp, start_date, end_date, is_half_day=is_half_day)
    except Exception as exc:
        return {"data": {"ready": False, "error": str(exc)}}

    # Check policy rules read-only
    issues = []
    if is_half_day and not lt.allow_half_day:
        issues.append(f"Half-day leave is not allowed for {lt.name}.")
    policy = LeavePolicy.objects.filter(leave_type=lt, is_active=True).first()
    if policy:
        if policy.applicable_employment_types and emp.employment_type not in policy.applicable_employment_types:
            issues.append(f"{lt.name} is not applicable for {emp.employment_type} employees.")
        if (start_date - emp.joining_date).days < policy.applicable_after_days:
            issues.append(f"Eligible after {policy.applicable_after_days} days from joining date.")
    if lt.max_consecutive_days and total_days > lt.max_consecutive_days:
        issues.append(f"Exceeds maximum consecutive days ({lt.max_consecutive_days}).")
    if LeaveRequest.objects.filter(
        employee=emp, status__in=["PENDING", "APPROVED"], start_date__lte=end_date, end_date__gte=start_date
    ).exists():
        issues.append("Overlaps with an existing pending or approved leave request.")

    bal = get_or_initialize_balance(emp, lt, start_date.year)
    if lt.is_paid and not lt.allow_negative_balance and bal.available < total_days:
        issues.append(f"Insufficient balance (available: {_to_float(bal.available)}, requested: {_to_float(total_days)}).")

    if issues:
        return {
            "data": {
                "ready": False,
                "leave_type": lt.name,
                "leave_type_code": lt.code,
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
                "total_days": _to_float(total_days),
                "available_balance": _to_float(bal.available),
                "policy_issues": issues,
            }
        }

    pending_action = {
        "action_type": "CREATE_LEAVE_REQUEST",
        "title": "Confirm Leave Request",
        "summary": f"{lt.name} ({lt.code}) from {start_date.isoformat()} to {end_date.isoformat()} ({_to_float(total_days)} day(s))",
        "payload": {
            "leave_type_id": lt.id,
            "leave_type_code": lt.code,
            "leave_type_name": lt.name,
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "total_days": _to_float(total_days),
            "is_half_day": is_half_day,
            "half_day_session": half_day_session if is_half_day else "",
            "reason": reason,
            "available_balance": _to_float(bal.available),
        },
    }
    return {
        "data": {"ready": True, "confirmation_required": True, **pending_action["payload"]},
        "pending_action": pending_action,
    }


def tool_get_attendance_summary(user, args: dict) -> dict:
    emp = _require_employee(user)
    today = timezone.localdate()
    year = int(args.get("year") or today.year)
    month = int(args.get("month") or today.month)
    compare_previous = bool(args.get("compare_previous", False))

    def _summarize(y: int, m: int) -> dict:
        m_start, m_end = _month_bounds(y, m)
        end_bound = min(m_end, today) if (y == today.year and m == today.month) else m_end
        records = AttendanceRecord.objects.filter(employee=emp, date__gte=m_start, date__lte=m_end)
        settings_obj = CompanySettings.get_solo()
        weekly_offs = set(settings_obj.weekly_off_days or [5, 6])
        holidays = set(
            Holiday.objects.filter(date__gte=m_start, date__lte=m_end, is_active=True)
            .filter(Q(location__isnull=True) | Q(location=emp.work_location))
            .values_list("date", flat=True)
        )
        recorded_dates = set(records.values_list("date", flat=True))
        missing_dates = []
        curr = m_start
        while curr <= end_bound:
            if curr >= emp.joining_date and curr.weekday() not in weekly_offs and curr not in holidays:
                if curr not in recorded_dates:
                    missing_dates.append(curr.isoformat())
            curr += timedelta(days=1)

        late_records = [
            {"date": r.date.isoformat(), "late_minutes": r.late_minutes}
            for r in records.filter(is_late=True).order_by("date")
        ]
        return {
            "year": y,
            "month": m,
            "label": m_start.strftime("%B %Y"),
            "present_days": records.filter(status="PRESENT").count(),
            "wfh_days": records.filter(status="WFH").count(),
            "half_days": records.filter(status="HALF_DAY").count(),
            "absent_days": records.filter(status="ABSENT").count(),
            "on_leave_days": records.filter(status="ON_LEAVE").count(),
            "late_check_ins_count": len(late_records),
            "late_check_ins": late_records[:10],
            "avg_working_hours": round(_to_float(records.aggregate(avg=Avg("working_hours"))["avg"]), 2),
            "total_working_hours": round(_to_float(records.aggregate(total=Sum("working_hours"))["total"]), 2),
            "missing_records_count": len(missing_dates),
            "missing_dates": missing_dates[:15],
        }

    current = _summarize(year, month)
    result = {"current": current}
    if compare_previous:
        prev_year, prev_month = (year - 1, 12) if month == 1 else (year, month - 1)
        result["previous"] = _summarize(prev_year, prev_month)
        chart_data = {
            "type": "bar",
            "title": f"Attendance Comparison ({result['previous']['label']} vs {current['label']})",
            "xKey": "metric",
            "series": [
                {"key": "previous", "name": result["previous"]["label"], "color": "#94a3b8"},
                {"key": "current", "name": current["label"], "color": "#4f46e5"},
            ],
            "data": [
                {"metric": "Present", "previous": result["previous"]["present_days"], "current": current["present_days"]},
                {"metric": "WFH", "previous": result["previous"]["wfh_days"], "current": current["wfh_days"]},
                {"metric": "Absent", "previous": result["previous"]["absent_days"], "current": current["absent_days"]},
                {"metric": "Late", "previous": result["previous"]["late_check_ins_count"], "current": current["late_check_ins_count"]},
            ],
        }
        return {"data": result, "chart_data": chart_data}

    return {"data": result}


def tool_get_payslip(user, args: dict) -> dict:
    emp = _require_employee(user)
    # Employees can ONLY read their own PUBLISHED payslips
    qs = Payslip.objects.filter(employee=emp, is_published=True).select_related("payroll_item")
    month = args.get("month")
    year = args.get("year")
    compare_previous = bool(args.get("compare_previous", False))

    def _serialize(ps: Payslip) -> dict:
        item = ps.payroll_item
        return {
            "payslip_number": ps.payslip_number,
            "month": ps.month,
            "year": ps.year,
            "period": date(ps.year, ps.month, 1).strftime("%B %Y"),
            "payable_days": _to_float(item.payable_days),
            "total_days": item.total_days,
            "lop_days": _to_float(item.lop_days),
            "gross_earnings": _to_float(item.gross_earnings),
            "arrears_and_reimbursements": _to_float(item.arrears_and_reimbursements),
            "earnings_breakdown": item.earnings_breakdown,
            "deductions_breakdown": item.deductions_breakdown,
            "epf_employee": _to_float(item.epf_employee),
            "esi_employee": _to_float(item.esi_employee),
            "professional_tax": _to_float(item.professional_tax),
            "tds": _to_float(item.tds),
            "lop_deduction": _to_float(item.lop_deduction),
            "other_deductions": _to_float(item.other_deductions),
            "total_deductions": _to_float(item.total_deductions),
            "net_pay": _to_float(item.net_pay),
        }

    if month and year:
        ps = qs.filter(month=int(month), year=int(year)).first()
        if not ps:
            return {"data": {"found": False, "message": f"No published payslip found for {year}-{int(month):02d}."}}
        result = {"found": True, "payslip": _serialize(ps)}
    else:
        ps = qs.order_by("-year", "-month").first()
        if not ps:
            return {"data": {"found": False, "message": "No published payslips are available yet."}}
        result = {"found": True, "payslip": _serialize(ps)}

    if compare_previous and ps:
        prev = qs.filter(
            Q(year__lt=ps.year) | Q(year=ps.year, month__lt=ps.month)
        ).order_by("-year", "-month").first()
        if prev:
            prev_data = _serialize(prev)
            result["previous_payslip"] = prev_data
            result["delta"] = {
                "gross_change": round(result["payslip"]["gross_earnings"] - prev_data["gross_earnings"], 2),
                "deductions_change": round(result["payslip"]["total_deductions"] - prev_data["total_deductions"], 2),
                "net_pay_change": round(result["payslip"]["net_pay"] - prev_data["net_pay"], 2),
            }
            chart_data = {
                "type": "bar",
                "title": f"Payslip Comparison ({prev_data['period']} vs {result['payslip']['period']})",
                "xKey": "component",
                "series": [
                    {"key": "previous", "name": prev_data["period"], "color": "#94a3b8"},
                    {"key": "current", "name": result["payslip"]["period"], "color": "#4f46e5"},
                ],
                "data": [
                    {"component": "Gross", "previous": prev_data["gross_earnings"], "current": result["payslip"]["gross_earnings"]},
                    {"component": "Deductions", "previous": prev_data["total_deductions"], "current": result["payslip"]["total_deductions"]},
                    {"component": "Net Pay", "previous": prev_data["net_pay"], "current": result["payslip"]["net_pay"]},
                ],
            }
            return {"data": result, "chart_data": chart_data}

    return {"data": result}


def tool_get_holiday_list(user, args: dict) -> dict:
    emp = get_employee_for_user(user)
    today = timezone.localdate()
    include_past = bool(args.get("include_past", False))
    qs = Holiday.objects.filter(is_active=True)
    if emp and emp.work_location_id:
        qs = qs.filter(Q(location__isnull=True) | Q(location=emp.work_location))
    if not include_past:
        qs = qs.filter(date__gte=today)
    else:
        qs = qs.filter(date__year=int(args.get("year") or today.year))

    holidays = [
        {
            "name": h.name,
            "date": h.date.isoformat(),
            "day": h.date.strftime("%A"),
            "type": h.holiday_type,
            "location": h.location.name if h.location else "All Locations",
        }
        for h in qs.order_by("date")[:15]
    ]
    return {"data": {"holidays": holidays, "count": len(holidays)}}


def tool_search_hr_policies(user, args: dict) -> dict:
    query = (args.get("query") or "").strip()
    if not query:
        return {"data": {"matches": []}, "sources": []}
    category = args.get("category") or None
    chunks = retrieve_relevant_chunks(user, query, category=category)
    sources = [
        {
            "document_id": c["document_id"],
            "document_title": c["document_title"],
            "category": c["category"],
            "version": c["version"],
            "section_title": c["section_title"],
            "page_number": c["page_number"],
            "score": c["score"],
            "excerpt": c["content"][:240],
        }
        for c in chunks
    ]
    return {"data": {"matches": chunks}, "sources": sources}


# ---------------------------------------------------------------------------
# Manager / HR / Payroll Analytics Tools
# ---------------------------------------------------------------------------

def tool_get_department_statistics(user, args: dict) -> dict:
    if not user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_MANAGER):
        raise PermissionDenied("You are not authorized to view organization statistics.")

    today = timezone.localdate()
    active_filter = Q(status__in=["ACTIVE", "PROBATION", "NOTICE_PERIOD"])
    total_active = Employee.objects.filter(active_filter).count()
    joined_this_month = Employee.objects.filter(
        joining_date__year=today.year, joining_date__month=today.month
    ).count()

    if user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN):
        dept_rows = list(
            Department.objects.annotate(
                active_count=Count("employees", filter=Q(employees__status__in=["ACTIVE", "PROBATION", "NOTICE_PERIOD"]))
            )
            .filter(active_count__gt=0)
            .order_by("-active_count")
            .values("name", "code", "active_count")
        )
        chart_data = {
            "type": "bar",
            "title": "Active Employees by Department",
            "xKey": "name",
            "series": [{"key": "active_count", "name": "Employees", "color": "#4f46e5"}],
            "data": dept_rows,
        }
        return {
            "data": {
                "total_active_employees": total_active,
                "joined_this_month": joined_this_month,
                "departments": dept_rows,
            },
            "chart_data": chart_data,
        }

    # Manager scope: direct reports only
    emp = _require_employee(user)
    direct_reports = Employee.objects.filter(
        reporting_manager=emp, status__in=["ACTIVE", "PROBATION", "NOTICE_PERIOD"]
    )
    return {
        "data": {
            "scope": "direct_reports",
            "team_size": direct_reports.count(),
            "members": [
                {
                    "employee_id": m.employee_id,
                    "name": m.full_name,
                    "designation": m.designation.title if m.designation else None,
                    "status": m.status,
                }
                for m in direct_reports.select_related("designation")[:20]
            ],
        }
    }


def tool_get_attendance_analytics(user, args: dict) -> dict:
    if not user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_MANAGER):
        raise PermissionDenied("Not authorized for attendance analytics.")
    today = timezone.localdate()
    year = int(args.get("year") or today.year)
    month = int(args.get("month") or today.month)
    qs = AttendanceRecord.objects.filter(date__year=year, date__month=month)
    if not user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN):
        emp = _require_employee(user)
        qs = qs.filter(employee__reporting_manager=emp)

    breakdown = list(qs.values("status").annotate(count=Count("id")).order_by("-count"))
    late_count = qs.filter(is_late=True).count()
    avg_hours = round(_to_float(qs.aggregate(avg=Avg("working_hours"))["avg"]), 2)
    chart_data = {
        "type": "bar",
        "title": f"Attendance Breakdown ({date(year, month, 1).strftime('%B %Y')})",
        "xKey": "status",
        "series": [{"key": "count", "name": "Records", "color": "#0ea5e9"}],
        "data": breakdown,
    }
    return {
        "data": {
            "year": year,
            "month": month,
            "breakdown": breakdown,
            "late_check_ins": late_count,
            "avg_working_hours": avg_hours,
        },
        "chart_data": chart_data,
    }


def tool_get_leave_analytics(user, args: dict) -> dict:
    if not user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_MANAGER):
        raise PermissionDenied("Not authorized for leave analytics.")
    year = int(args.get("year") or timezone.localdate().year)
    qs = LeaveRequest.objects.filter(status="APPROVED", start_date__year=year)
    if not user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN):
        emp = _require_employee(user)
        qs = qs.filter(employee__reporting_manager=emp)

    by_dept = [
        {"department": r["employee__department__name"] or "Unassigned", "days": _to_float(r["days"]), "requests": r["requests"]}
        for r in qs.values("employee__department__name")
        .annotate(days=Sum("total_days"), requests=Count("id"))
        .order_by("-days")
    ]
    by_type = [
        {"leave_type": r["leave_type__name"], "code": r["leave_type__code"], "days": _to_float(r["days"])}
        for r in qs.values("leave_type__name", "leave_type__code")
        .annotate(days=Sum("total_days"))
        .order_by("-days")
    ]
    chart_data = {
        "type": "bar",
        "title": f"Department Leave Usage ({year})",
        "xKey": "department",
        "series": [{"key": "days", "name": "Approved Days", "color": "#6366f1"}],
        "data": by_dept,
    }
    return {"data": {"year": year, "by_department": by_dept, "by_type": by_type}, "chart_data": chart_data}


def tool_get_payroll_analytics(user, args: dict) -> dict:
    if not user.has_role(ROLE_SUPER_ADMIN, ROLE_PAYROLL_ADMIN):
        raise PermissionDenied("Payroll expenditure analytics are restricted to Payroll/Super Admins.")
    limit = min(int(args.get("months") or 6), 12)
    runs = list(PayrollRun.objects.order_by("-year", "-month")[:limit])
    runs.reverse()
    rows = [
        {
            "period": date(r.year, r.month, 1).strftime("%b %Y"),
            "status": r.status,
            "employee_count": r.employee_count,
            "total_gross": _to_float(r.total_gross),
            "total_deductions": _to_float(r.total_deductions),
            "total_net": _to_float(r.total_net),
        }
        for r in runs
    ]
    chart_data = {
        "type": "bar",
        "title": "Monthly Payroll Expenditure",
        "xKey": "period",
        "series": [
            {"key": "total_gross", "name": "Gross", "color": "#4f46e5"},
            {"key": "total_net", "name": "Net Pay", "color": "#10b981"},
        ],
        "data": rows,
    }
    return {"data": {"runs": rows}, "chart_data": chart_data}


# ---------------------------------------------------------------------------
# Tool Registry (RBAC-filtered definitions for OpenAI tool calling)
# ---------------------------------------------------------------------------

TOOL_SPECS = [
    {
        "name": "get_employee_profile",
        "fn": tool_get_employee_profile,
        "roles": None,
        "description": "Retrieve the authenticated employee's basic profile, designation, department, reporting manager, shift, and joining date.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "get_leave_balance",
        "fn": tool_get_leave_balance,
        "roles": None,
        "description": "Get the authenticated employee's leave balance for each active leave type.",
        "parameters": {
            "type": "object",
            "properties": {"year": {"type": "integer", "description": "Calendar year (defaults to current year)."}},
            "required": [],
        },
    },
    {
        "name": "get_leave_history",
        "fn": tool_get_leave_history,
        "roles": None,
        "description": "Get the authenticated employee's recent leave requests including status and rejection/review notes.",
        "parameters": {
            "type": "object",
            "properties": {
                "status": {"type": "string", "enum": ["PENDING", "APPROVED", "REJECTED", "CANCELLED"]},
                "limit": {"type": "integer"},
            },
            "required": [],
        },
    },
    {
        "name": "get_leave_types_and_policies",
        "fn": tool_get_leave_types_and_policies,
        "roles": None,
        "description": "List configured leave types and their accrual/eligibility policies.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "prepare_leave_request",
        "fn": tool_prepare_leave_request,
        "roles": None,
        "description": "Validate and prepare a draft leave request for user confirmation. Never submits automatically.",
        "parameters": {
            "type": "object",
            "properties": {
                "leave_type_code": {"type": "string", "description": "Leave type code like CL, SL, EL."},
                "start_date": {"type": "string", "description": "YYYY-MM-DD"},
                "end_date": {"type": "string", "description": "YYYY-MM-DD"},
                "is_half_day": {"type": "boolean"},
                "half_day_session": {"type": "string", "enum": ["FIRST_HALF", "SECOND_HALF"]},
                "reason": {"type": "string"},
            },
            "required": ["leave_type_code", "start_date", "end_date"],
        },
    },
    {
        "name": "get_attendance_summary",
        "fn": tool_get_attendance_summary,
        "roles": None,
        "description": "Summarize the authenticated employee's attendance for a month, including absences, late check-ins, missing records, and optional previous-month comparison.",
        "parameters": {
            "type": "object",
            "properties": {
                "year": {"type": "integer"},
                "month": {"type": "integer"},
                "compare_previous": {"type": "boolean"},
            },
            "required": [],
        },
    },
    {
        "name": "get_payslip",
        "fn": tool_get_payslip,
        "roles": None,
        "description": "Fetch the authenticated employee's own published payslip breakdown and optional comparison with previous month.",
        "parameters": {
            "type": "object",
            "properties": {
                "month": {"type": "integer"},
                "year": {"type": "integer"},
                "compare_previous": {"type": "boolean"},
            },
            "required": [],
        },
    },
    {
        "name": "get_holiday_list",
        "fn": tool_get_holiday_list,
        "roles": None,
        "description": "Get upcoming company/public holidays for the employee's work location.",
        "parameters": {
            "type": "object",
            "properties": {
                "include_past": {"type": "boolean"},
                "year": {"type": "integer"},
            },
            "required": [],
        },
    },
    {
        "name": "search_hr_policies",
        "fn": tool_search_hr_policies,
        "roles": None,
        "description": "Search company-approved HR policy documents, employee handbook, and guidelines using RAG.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "category": {"type": "string"},
            },
            "required": ["query"],
        },
    },
    {
        "name": "get_department_statistics",
        "fn": tool_get_department_statistics,
        "roles": [ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_MANAGER],
        "description": "Get active employee counts, department-wise headcount, and joiners this month (HR/Super Admin) or direct report summary (Manager).",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "get_attendance_analytics",
        "fn": tool_get_attendance_analytics,
        "roles": [ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_MANAGER],
        "description": "Get monthly attendance statistics across the organization (HR) or team (Manager).",
        "parameters": {
            "type": "object",
            "properties": {"year": {"type": "integer"}, "month": {"type": "integer"}},
            "required": [],
        },
    },
    {
        "name": "get_leave_analytics",
        "fn": tool_get_leave_analytics,
        "roles": [ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_MANAGER],
        "description": "Get department-wise and leave-type-wise approved leave usage analytics.",
        "parameters": {
            "type": "object",
            "properties": {"year": {"type": "integer"}},
            "required": [],
        },
    },
    {
        "name": "get_payroll_analytics",
        "fn": tool_get_payroll_analytics,
        "roles": [ROLE_SUPER_ADMIN, ROLE_PAYROLL_ADMIN],
        "description": "Compare monthly payroll expenditure across recent payroll runs (Payroll/Super Admin only).",
        "parameters": {
            "type": "object",
            "properties": {"months": {"type": "integer"}},
            "required": [],
        },
    },
]

_TOOL_MAP = {spec["name"]: spec for spec in TOOL_SPECS}


def get_authorized_tool_schemas(user) -> list[dict]:
    """Return OpenAI tool schemas filtered strictly by the user's roles."""
    schemas = []
    for spec in TOOL_SPECS:
        allowed_roles = spec["roles"]
        if allowed_roles is None or user.has_role(*allowed_roles):
            schemas.append({
                "type": "function",
                "function": {
                    "name": spec["name"],
                    "description": spec["description"],
                    "parameters": spec["parameters"],
                },
            })
    return schemas


def execute_tool(user, name: str, args: dict | None = None, *, request=None) -> dict:
    spec = _TOOL_MAP.get(name)
    if not spec:
        raise ValidationError(f"Unknown tool: {name}")
    allowed_roles = spec["roles"]
    if allowed_roles is not None and not user.has_role(*allowed_roles):
        log_audit_event(
            actor=user,
            module="ai",
            action="ACCESS_DENIED",
            entity_type="AITool",
            entity_id=name,
            description=f"Unauthorized AI tool attempt: {name}",
            request=request,
        )
        raise PermissionDenied(f"You are not authorized to execute '{name}'.")

    result = spec["fn"](user, args or {})
    log_audit_event(
        actor=user,
        module="ai",
        action="QUERY",
        entity_type="AITool",
        entity_id=name,
        description=f"Executed AI tool '{name}'",
        metadata={"args": redact_sensitive_fields(args or {})},
        request=request,
    )
    return result


def execute_confirmed_action(user, pending_action: dict, *, request=None) -> dict:
    """Execute a server-stored, user-confirmed action using existing HRMS services."""
    action_type = (pending_action or {}).get("action_type")
    payload = (pending_action or {}).get("payload") or {}

    if action_type == "CREATE_LEAVE_REQUEST":
        emp = _require_employee(user)
        lt = LeaveType.objects.get(pk=payload["leave_type_id"])
        leave_req = apply_for_leave(
            employee=emp,
            leave_type=lt,
            start_date=date.fromisoformat(payload["start_date"]),
            end_date=date.fromisoformat(payload["end_date"]),
            is_half_day=bool(payload.get("is_half_day", False)),
            half_day_session=payload.get("half_day_session", ""),
            reason=payload.get("reason") or "Submitted via AI Assistant",
            actor=user,
            request=request,
        )
        return {
            "status": "submitted",
            "leave_request_id": leave_req.id,
            "leave_status": leave_req.status,
            "message": (
                f"Your {lt.name} request (#{leave_req.id}) for "
                f"{leave_req.start_date} to {leave_req.end_date} ({leave_req.total_days} day(s)) "
                f"has been submitted with status **{leave_req.status}**."
            ),
        }

    raise ValidationError(f"Unsupported confirmation action: {action_type}")
