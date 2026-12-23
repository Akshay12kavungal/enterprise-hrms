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
from apps.assets.models import AssetAssignment
from apps.attendance.models import AttendanceRecord
from apps.audit.services import log_audit_event
from apps.employees.models import Employee
from apps.leave_management.models import LeaveBalance, LeavePolicy, LeaveRequest, LeaveType
from apps.leave_management.services import apply_for_leave, calculate_leave_days, get_or_initialize_balance
from apps.notifications.models import Notification
from apps.offboarding.models import Resignation
from apps.onboarding.models import OnboardingChecklist
from apps.organization.models import CompanySettings, Department, Holiday
from apps.payroll.models import PayrollRun, Payslip
from apps.performance.models import Goal, PerformanceReview
from apps.projects.models import ProjectAssignment
from apps.recruitment.models import Candidate, Interview, JobOpening
from apps.timesheets.models import Timesheet
from .rag import get_accessible_documents_qs, retrieve_relevant_chunks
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
    category = args.get("category") or None
    ready_docs = get_accessible_documents_qs(user).filter(status="READY")
    available_documents = [
        {"title": d.title, "category": d.category, "version": d.version}
        for d in ready_docs.order_by("-updated_at")[:10]
    ]
    if not query:
        return {
            "data": {"matches": [], "available_documents": available_documents},
            "sources": [],
        }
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
    return {
        "data": {"matches": chunks, "available_documents": available_documents},
        "sources": sources,
    }


def tool_get_my_assets(user, args: dict) -> dict:
    emp = _require_employee(user)
    include_returned = bool(args.get("include_returned", False))
    qs = AssetAssignment.objects.filter(employee=emp).select_related("asset")
    if not include_returned:
        qs = qs.filter(status="ASSIGNED")
    rows = [
        {
            "asset_tag": a.asset.asset_tag,
            "name": a.asset.name,
            "category": a.asset.category,
            "brand": a.asset.brand,
            "model": a.asset.model_name,
            "serial_number": a.asset.serial_number,
            "assigned_date": a.assigned_date.isoformat(),
            "return_date": a.return_date.isoformat() if a.return_date else None,
            "status": a.status,
            "condition": a.condition_on_return or a.condition_on_issue,
            "warranty_expiry": a.asset.warranty_expiry.isoformat() if a.asset.warranty_expiry else None,
        }
        for a in qs.order_by("-assigned_date")[:20]
    ]
    return {"data": {"assets": rows, "count": len(rows)}}


def tool_get_my_projects(user, args: dict) -> dict:
    emp = _require_employee(user)
    include_inactive = bool(args.get("include_inactive", False))
    qs = ProjectAssignment.objects.filter(employee=emp).select_related("project", "project__manager")
    if not include_inactive:
        qs = qs.filter(is_active=True)
    rows = [
        {
            "project_name": pa.project.name,
            "project_code": pa.project.code,
            "role_in_project": pa.role_in_project,
            "allocation_percent": pa.allocation_percent,
            "project_status": pa.project.status,
            "is_billable": pa.project.is_billable,
            "manager": pa.project.manager.full_name if pa.project.manager else None,
            "start_date": pa.start_date.isoformat(),
            "end_date": pa.end_date.isoformat() if pa.end_date else None,
            "is_active": pa.is_active,
        }
        for pa in qs.order_by("-start_date")[:20]
    ]
    return {"data": {"projects": rows, "count": len(rows)}}


def tool_get_my_timesheets(user, args: dict) -> dict:
    emp = _require_employee(user)
    today = timezone.localdate()
    year = int(args.get("year") or today.year)
    month = int(args.get("month") or today.month)
    status_filter = (args.get("status") or "").upper().strip()

    qs = Timesheet.objects.filter(employee=emp, date__year=year, date__month=month).select_related("project")
    if status_filter in {"DRAFT", "SUBMITTED", "APPROVED", "REJECTED"}:
        qs = qs.filter(status=status_filter)

    total_hours = _to_float(qs.aggregate(total=Sum("hours"))["total"])
    billable_hours = _to_float(qs.filter(is_billable=True).aggregate(total=Sum("hours"))["total"])
    by_status = list(qs.values("status").annotate(count=Count("id"), hours=Sum("hours")).order_by("status"))
    entries = [
        {
            "id": t.id,
            "date": t.date.isoformat(),
            "project": t.project.name if t.project else "—",
            "hours": _to_float(t.hours),
            "is_billable": t.is_billable,
            "status": t.status,
            "task_summary": t.task_summary,
        }
        for t in qs.order_by("-date")[:15]
    ]
    status_rows = [
        {"status": r["status"], "count": r["count"], "hours": _to_float(r["hours"])}
        for r in by_status
    ]
    chart_data = None
    if status_rows:
        chart_data = {
            "type": "bar",
            "title": f"Timesheet Hours by Status ({date(year, month, 1).strftime('%B %Y')})",
            "xKey": "status",
            "series": [{"key": "hours", "name": "Hours", "color": "#4f46e5"}],
            "data": status_rows,
        }
    return {
        "data": {
            "year": year,
            "month": month,
            "label": date(year, month, 1).strftime("%B %Y"),
            "total_hours": round(total_hours, 2),
            "billable_hours": round(billable_hours, 2),
            "non_billable_hours": round(total_hours - billable_hours, 2),
            "by_status": status_rows,
            "entries": entries,
        },
        "chart_data": chart_data,
    }


def tool_get_my_goals_and_reviews(user, args: dict) -> dict:
    emp = _require_employee(user)
    goals = [
        {
            "title": g.title,
            "cycle": g.cycle.name if g.cycle else None,
            "kpi_metric": g.kpi_metric,
            "weightage": _to_float(g.weightage),
            "progress_percent": g.progress_percent,
            "status": g.status,
            "target_date": g.target_date.isoformat() if g.target_date else None,
        }
        for g in Goal.objects.filter(employee=emp).select_related("cycle").order_by("-updated_at")[:15]
    ]
    reviews = [
        {
            "cycle": r.cycle.name if r.cycle else None,
            "status": r.status,
            "reviewer": r.reviewer.full_name if r.reviewer else None,
            "self_rating": _to_float(r.self_rating) if r.self_rating is not None else None,
            "manager_rating": _to_float(r.manager_rating) if r.manager_rating is not None else None,
            "final_rating": _to_float(r.final_rating) if r.final_rating is not None else None,
            "manager_feedback": r.manager_feedback[:300] if r.manager_feedback else "",
            "promotion_recommended": r.promotion_recommended,
        }
        for r in PerformanceReview.objects.filter(employee=emp).select_related("cycle", "reviewer").order_by("-created_at")[:5]
    ]
    return {"data": {"goals": goals, "reviews": reviews}}


def tool_get_my_notifications(user, args: dict) -> dict:
    unread_only = bool(args.get("unread_only", False))
    limit = min(int(args.get("limit") or 10), 25)
    qs = Notification.objects.filter(recipient=user)
    unread_count = qs.filter(is_read=False).count()
    if unread_only:
        qs = qs.filter(is_read=False)
    items = [
        {
            "title": n.title,
            "message": n.message,
            "level": n.level,
            "is_read": n.is_read,
            "created_at": n.created_at.isoformat(),
        }
        for n in qs[:limit]
    ]
    return {"data": {"unread_count": unread_count, "notifications": items}}


def tool_get_my_onboarding_offboarding(user, args: dict) -> dict:
    emp = _require_employee(user)
    checklist = OnboardingChecklist.objects.filter(employee=emp).select_related("buddy").prefetch_related("tasks").first()
    onboarding_data = None
    if checklist:
        tasks = list(checklist.tasks.all())
        completed = sum(1 for t in tasks if t.is_completed)
        onboarding_data = {
            "status": checklist.status,
            "buddy": checklist.buddy.full_name if checklist.buddy else None,
            "target_completion_date": checklist.target_completion_date.isoformat() if checklist.target_completion_date else None,
            "completed_tasks": completed,
            "total_tasks": len(tasks),
            "pending_tasks": [
                {"title": t.title, "category": t.category, "due_date": t.due_date.isoformat() if t.due_date else None}
                for t in tasks if not t.is_completed
            ][:10],
        }

    resignation = Resignation.objects.filter(employee=emp).first()
    offboarding_data = None
    if resignation:
        offboarding_data = {
            "status": resignation.status,
            "resignation_date": resignation.resignation_date.isoformat(),
            "proposed_last_working_day": resignation.proposed_last_working_day.isoformat(),
            "approved_last_working_day": resignation.approved_last_working_day.isoformat() if resignation.approved_last_working_day else None,
        }
    return {"data": {"onboarding": onboarding_data, "offboarding": offboarding_data}}


def tool_search_employee_directory(user, args: dict) -> dict:
    query = (args.get("query") or "").strip()
    is_privileged = user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_MANAGER)
    qs = Employee.objects.filter(status__in=["ACTIVE", "PROBATION", "NOTICE_PERIOD"]).select_related(
        "department", "designation", "work_location", "reporting_manager"
    )
    if query:
        qs = qs.filter(
            Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
            | Q(employee_id__icontains=query)
            | Q(work_email__icontains=query)
            | Q(department__name__icontains=query)
            | Q(designation__title__icontains=query)
        )
    limit = min(int(args.get("limit") or 10), 25)
    rows = []
    for e in qs.order_by("first_name", "last_name")[:limit]:
        row = {
            "employee_id": e.employee_id,
            "full_name": e.full_name,
            "work_email": e.work_email,
            "department": e.department.name if e.department else None,
            "designation": e.designation.title if e.designation else None,
            "work_location": f"{e.work_location.name}, {e.work_location.city}" if e.work_location else None,
            "reporting_manager": e.reporting_manager.full_name if e.reporting_manager else None,
        }
        if is_privileged:
            row["status"] = e.status
            row["joining_date"] = e.joining_date.isoformat()
        rows.append(row)
    return {"data": {"query": query, "count": len(rows), "employees": rows}}


# ---------------------------------------------------------------------------
# Manager / HR / Payroll Analytics Tools
# ---------------------------------------------------------------------------

def tool_get_pending_approvals(user, args: dict) -> dict:
    if not user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_MANAGER):
        raise PermissionDenied("Pending approvals are restricted to Managers, HR Admins, and Super Admins.")

    is_org_admin = user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN)
    leave_qs = LeaveRequest.objects.filter(status="PENDING").select_related("employee", "leave_type")
    ts_qs = Timesheet.objects.filter(status="SUBMITTED").select_related("employee", "project")
    if not is_org_admin:
        emp = _require_employee(user)
        leave_qs = leave_qs.filter(employee__reporting_manager=emp)
        ts_qs = ts_qs.filter(employee__reporting_manager=emp)

    pending_leaves = [
        {
            "id": lr.id,
            "employee": f"{lr.employee.full_name} ({lr.employee.employee_id})",
            "leave_type": lr.leave_type.name,
            "start_date": lr.start_date.isoformat(),
            "end_date": lr.end_date.isoformat(),
            "total_days": _to_float(lr.total_days),
            "reason": lr.reason[:120],
        }
        for lr in leave_qs.order_by("created_at")[:15]
    ]
    pending_timesheets = [
        {
            "id": ts.id,
            "employee": f"{ts.employee.full_name} ({ts.employee.employee_id})",
            "project": ts.project.name if ts.project else "—",
            "date": ts.date.isoformat(),
            "hours": _to_float(ts.hours),
        }
        for ts in ts_qs.order_by("date")[:15]
    ]
    return {
        "data": {
            "scope": "organization" if is_org_admin else "direct_reports",
            "pending_leave_count": leave_qs.count(),
            "pending_timesheet_count": ts_qs.count(),
            "pending_leaves": pending_leaves,
            "pending_timesheets": pending_timesheets,
        }
    }


def tool_get_recruitment_summary(user, args: dict) -> dict:
    if not user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_MANAGER):
        raise PermissionDenied("Recruitment data is restricted to Managers, HR Admins, and Super Admins.")

    is_org_admin = user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN)
    now = timezone.now()
    jobs_qs = JobOpening.objects.filter(status="OPEN").select_related("department")
    candidates_qs = Candidate.objects.all()
    interviews_qs = Interview.objects.filter(status="SCHEDULED", scheduled_at__gte=now).select_related(
        "candidate", "candidate__job_opening", "interviewer"
    )
    if not is_org_admin:
        emp = _require_employee(user)
        jobs_qs = jobs_qs.filter(hiring_manager=emp)
        candidates_qs = candidates_qs.filter(job_opening__hiring_manager=emp)
        interviews_qs = interviews_qs.filter(Q(interviewer=emp) | Q(candidate__job_opening__hiring_manager=emp))

    stage_breakdown = list(candidates_qs.values("stage").annotate(count=Count("id")).order_by("-count"))
    open_jobs = [
        {
            "code": j.code,
            "title": j.title,
            "department": j.department.name if j.department else "—",
            "positions": j.positions_count,
        }
        for j in jobs_qs.order_by("-created_at")[:15]
    ]
    upcoming_interviews = [
        {
            "candidate": f"{i.candidate.first_name} {i.candidate.last_name}",
            "job": i.candidate.job_opening.title if i.candidate.job_opening else "—",
            "round": i.round_name,
            "scheduled_at": i.scheduled_at.isoformat(),
            "interviewer": i.interviewer.full_name if i.interviewer else "—",
        }
        for i in interviews_qs.order_by("scheduled_at")[:10]
    ]
    chart_data = None
    if stage_breakdown:
        chart_data = {
            "type": "bar",
            "title": "Candidate Pipeline by Stage",
            "xKey": "stage",
            "series": [{"key": "count", "name": "Candidates", "color": "#4f46e5"}],
            "data": stage_breakdown,
        }
    return {
        "data": {
            "scope": "organization" if is_org_admin else "assigned_hiring",
            "open_job_count": jobs_qs.count(),
            "total_candidates": candidates_qs.count(),
            "open_jobs": open_jobs,
            "stage_breakdown": stage_breakdown,
            "upcoming_interviews": upcoming_interviews,
        },
        "chart_data": chart_data,
    }


def tool_get_onboarding_offboarding_summary(user, args: dict) -> dict:
    if not user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN):
        raise PermissionDenied("Onboarding and offboarding summaries are restricted to HR/Super Admins.")

    active_onboarding = [
        {
            "employee": f"{c.employee.full_name} ({c.employee.employee_id})",
            "status": c.status,
            "target_date": c.target_completion_date.isoformat() if c.target_completion_date else None,
        }
        for c in OnboardingChecklist.objects.exclude(status="COMPLETED").select_related("employee")[:15]
    ]
    active_resignations = [
        {
            "employee": f"{r.employee.full_name} ({r.employee.employee_id})",
            "status": r.status,
            "resignation_date": r.resignation_date.isoformat(),
            "last_working_day": (r.approved_last_working_day or r.proposed_last_working_day).isoformat(),
        }
        for r in Resignation.objects.exclude(status__in=["WITHDRAWN", "COMPLETED"]).select_related("employee")[:15]
    ]
    return {
        "data": {
            "active_onboarding_count": len(active_onboarding),
            "active_onboarding": active_onboarding,
            "active_resignations_count": len(active_resignations),
            "active_resignations": active_resignations,
        }
    }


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


def tool_get_daily_attendance_status(user, args: dict) -> dict:
    if not user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_MANAGER):
        raise PermissionDenied("Daily employee attendance status is restricted to Managers, HR Admins, and Super Admins.")

    today = timezone.localdate()
    date_str = (args.get("date") or "").strip()
    target_date = date.fromisoformat(date_str) if date_str else today
    is_org_admin = user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN)

    emp_qs = Employee.objects.filter(
        status__in=["ACTIVE", "PROBATION", "NOTICE_PERIOD"],
        joining_date__lte=target_date,
    ).select_related("department")
    if not is_org_admin:
        mgr_emp = _require_employee(user)
        emp_qs = emp_qs.filter(reporting_manager=mgr_emp)

    records = AttendanceRecord.objects.filter(
        date=target_date, employee__in=emp_qs
    ).select_related("employee", "employee__department")
    rec_by_emp = {r.employee_id: r for r in records}

    def _fmt(e):
        return {
            "employee_id": e.employee_id,
            "name": e.full_name,
            "department": e.department.name if e.department else "—",
        }

    absent, on_leave, present, wfh, half_day, late, not_marked = [], [], [], [], [], [], []
    for e in emp_qs.order_by("first_name", "last_name"):
        rec = rec_by_emp.get(e.id)
        if not rec:
            not_marked.append(_fmt(e))
            continue
        if rec.is_late:
            late.append({**_fmt(e), "late_minutes": rec.late_minutes})
        if rec.status == "ABSENT":
            absent.append(_fmt(e))
        elif rec.status == "ON_LEAVE":
            on_leave.append(_fmt(e))
        elif rec.status == "PRESENT":
            present.append(_fmt(e))
        elif rec.status == "WFH":
            wfh.append(_fmt(e))
        elif rec.status == "HALF_DAY":
            half_day.append(_fmt(e))

    chart_data = {
        "type": "bar",
        "title": f"Daily Attendance ({target_date.isoformat()})",
        "xKey": "status",
        "series": [{"key": "count", "name": "Employees", "color": "#4f46e5"}],
        "data": [
            {"status": "Present", "count": len(present)},
            {"status": "WFH", "count": len(wfh)},
            {"status": "On Leave", "count": len(on_leave)},
            {"status": "Absent", "count": len(absent)},
            {"status": "Not Marked", "count": len(not_marked)},
        ],
    }
    return {
        "data": {
            "date": target_date.isoformat(),
            "scope": "organization" if is_org_admin else "direct_reports",
            "total_employees": emp_qs.count(),
            "present_count": len(present),
            "wfh_count": len(wfh),
            "half_day_count": len(half_day),
            "on_leave_count": len(on_leave),
            "absent_count": len(absent),
            "late_count": len(late),
            "not_marked_count": len(not_marked),
            "absent": absent[:25],
            "on_leave": on_leave[:25],
            "late": late[:25],
            "not_marked": not_marked[:25],
        },
        "chart_data": chart_data,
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
        "name": "get_my_assets",
        "fn": tool_get_my_assets,
        "roles": None,
        "description": "List company assets (laptop, monitor, accessories, etc.) assigned to the authenticated employee.",
        "parameters": {
            "type": "object",
            "properties": {"include_returned": {"type": "boolean"}},
            "required": [],
        },
    },
    {
        "name": "get_my_projects",
        "fn": tool_get_my_projects,
        "roles": None,
        "description": "List projects assigned to the authenticated employee with role, allocation %, and manager.",
        "parameters": {
            "type": "object",
            "properties": {"include_inactive": {"type": "boolean"}},
            "required": [],
        },
    },
    {
        "name": "get_my_timesheets",
        "fn": tool_get_my_timesheets,
        "roles": None,
        "description": "Summarize the authenticated employee's timesheet hours (billable/non-billable, by status, and recent entries) for a given month.",
        "parameters": {
            "type": "object",
            "properties": {
                "year": {"type": "integer"},
                "month": {"type": "integer"},
                "status": {"type": "string", "enum": ["DRAFT", "SUBMITTED", "APPROVED", "REJECTED"]},
            },
            "required": [],
        },
    },
    {
        "name": "get_my_goals_and_reviews",
        "fn": tool_get_my_goals_and_reviews,
        "roles": None,
        "description": "Retrieve the authenticated employee's performance goals, KPI progress, and recent appraisal reviews.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "get_my_notifications",
        "fn": tool_get_my_notifications,
        "roles": None,
        "description": "Retrieve recent or unread HRMS notifications for the authenticated user.",
        "parameters": {
            "type": "object",
            "properties": {
                "unread_only": {"type": "boolean"},
                "limit": {"type": "integer"},
            },
            "required": [],
        },
    },
    {
        "name": "get_my_onboarding_offboarding",
        "fn": tool_get_my_onboarding_offboarding,
        "roles": None,
        "description": "Check the authenticated employee's onboarding checklist progress and/or resignation/offboarding status.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "search_employee_directory",
        "fn": tool_search_employee_directory,
        "roles": None,
        "description": "Search the company employee directory by name, employee ID, email, department, or designation (returns non-sensitive contact info only).",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "limit": {"type": "integer"},
            },
            "required": [],
        },
    },
    {
        "name": "get_pending_approvals",
        "fn": tool_get_pending_approvals,
        "roles": [ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_MANAGER],
        "description": "List pending leave requests and submitted timesheets awaiting approval (direct reports for Managers, org-wide for HR/Super Admin).",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "get_recruitment_summary",
        "fn": tool_get_recruitment_summary,
        "roles": [ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_MANAGER],
        "description": "Get open job openings, candidate pipeline breakdown by stage, and upcoming interviews.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "get_onboarding_offboarding_summary",
        "fn": tool_get_onboarding_offboarding_summary,
        "roles": [ROLE_SUPER_ADMIN, ROLE_HR_ADMIN],
        "description": "Get active onboarding checklists and ongoing resignations/offboarding queue (HR/Super Admin only).",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "get_department_statistics",
        "fn": tool_get_department_statistics,
        "roles": [ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_MANAGER],
        "description": "Get active employee counts, department-wise headcount, and joiners this month (HR/Super Admin) or direct report summary (Manager).",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "get_daily_attendance_status",
        "fn": tool_get_daily_attendance_status,
        "roles": [ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_MANAGER],
        "description": "Get who is absent, on leave, present, WFH, late, or not checked in for a specific day (defaults to today). Scoped to direct reports for Managers and org-wide for HR/Super Admin.",
        "parameters": {
            "type": "object",
            "properties": {"date": {"type": "string", "description": "YYYY-MM-DD (defaults to today)."}},
            "required": [],
        },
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


def get_user_capabilities(user) -> dict:
    """Return role-tailored capabilities and suggested questions for the authenticated user."""
    roles = list(user.role_codes)
    suggestions = [
        "Check my leave balance",
        "Summarize my attendance this month",
        "Explain my latest payslip",
        "Show my assigned assets",
        "Show my timesheets this month",
        "Show my performance goals",
    ]
    categories = [
        "Profile & Directory",
        "Leave (Balance, History, Apply with Confirmation)",
        "Attendance & Holidays",
        "Payslips (Published only)",
        "Assets, Projects & Timesheets",
        "Goals, Reviews & Notifications",
        "Onboarding / Offboarding Status",
        "HR Policy Search (RAG)",
    ]

    if user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN):
        categories.extend([
            "Pending Leave & Timesheet Approvals (Org-wide)",
            "Department & Headcount Analytics",
            "Attendance & Leave Analytics",
            "Recruitment Pipeline & Interviews",
            "Onboarding & Offboarding Queue",
        ])
        suggestions = [
            "Show pending approvals",
            "How many employees are currently active?",
            "Show recruitment pipeline summary",
            "Show active onboarding and offboarding",
            "Show department-wise leave usage",
            "Show monthly attendance statistics",
        ]
    elif user.has_role(ROLE_MANAGER):
        categories.extend([
            "Pending Team Approvals (Leave & Timesheets)",
            "Direct Reports Summary",
            "Team Attendance & Leave Analytics",
            "Assigned Hiring & Interviews",
        ])
        suggestions = [
            "Show pending approvals for my team",
            "Show my direct reports",
            "Show team attendance statistics",
            "Show my upcoming interviews",
            "Check my leave balance",
            "Show my timesheets this month",
        ]

    if user.has_role(ROLE_SUPER_ADMIN, ROLE_PAYROLL_ADMIN):
        categories.append("Payroll Expenditure Analytics")
        if not user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN):
            suggestions = [
                "Show payroll expenditure analytics",
                "Explain my latest payslip",
                "Check my leave balance",
                "Summarize my attendance this month",
                "Show my assigned assets",
                "Search HR policies",
            ]
        elif "Show payroll expenditure analytics" not in suggestions:
            suggestions[-1] = "Show payroll expenditure analytics"

    tool_names = [s["function"]["name"] for s in get_authorized_tool_schemas(user)]
    return {
        "roles": roles,
        "categories": categories,
        "suggested_questions": suggestions,
        "authorized_tools": tool_names,
    }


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
