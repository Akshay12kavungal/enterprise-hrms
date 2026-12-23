import json
import re
from datetime import datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from apps.audit.services import log_audit_event
from apps.employees.models import Employee
from apps.organization.models import Shift
from .models import AttendanceCorrectionRequest, AttendanceRecord, WFHRequest

_SESSIONS_RE = re.compile(r"\n?__sessions__=(\[.*?\])\s*$", re.DOTALL)


def parse_attendance_sessions(record: AttendanceRecord) -> dict:
    """
    Extract punch sessions and compute break & worked totals from AttendanceRecord.
    Falls back cleanly to [record.check_in -> record.check_out] for older records.
    """
    raw_notes = record.notes or ""
    match = _SESSIONS_RE.search(raw_notes)
    raw_sessions = []
    clean_notes = raw_notes
    if match:
        clean_notes = raw_notes[: match.start()].strip()
        try:
            raw_sessions = json.loads(match.group(1))
        except Exception:
            raw_sessions = []

    if not raw_sessions and record.check_in:
        raw_sessions = [
            {
                "in": record.check_in.isoformat(),
                "out": record.check_out.isoformat() if record.check_out else None,
            }
        ]

    sessions = []
    total_worked_min = 0
    total_break_min = 0
    break_count = 0
    prev_out_dt = None

    for item in raw_sessions:
        in_str = item.get("in")
        out_str = item.get("out")
        if not in_str:
            continue
        try:
            in_dt = datetime.fromisoformat(in_str)
            out_dt = datetime.fromisoformat(out_str) if out_str else None
        except ValueError:
            continue

        if prev_out_dt and in_dt > prev_out_dt:
            gap_min = int((in_dt - prev_out_dt).total_seconds() // 60)
            if gap_min >= 0:
                total_break_min += gap_min
                break_count += 1

        dur_min = None
        if out_dt and out_dt >= in_dt:
            dur_min = int((out_dt - in_dt).total_seconds() // 60)
            total_worked_min += dur_min
        prev_out_dt = out_dt

        sessions.append({
            "check_in": in_str,
            "check_out": out_str,
            "duration_minutes": dur_min,
        })

    return {
        "sessions": sessions,
        "break_minutes": total_break_min,
        "break_count": break_count,
        "worked_minutes": total_worked_min,
        "clean_notes": clean_notes,
    }


def _dump_notes_with_sessions(clean_notes: str, raw_sessions: list[dict]) -> str:
    payload = json.dumps(raw_sessions)
    base = (clean_notes or "").strip()
    if base:
        return f"{base}\n__sessions__={payload}"
    return f"__sessions__={payload}"


def _get_effective_shift(employee: Employee):
    if employee.shift:
        return employee.shift
    return Shift.objects.filter(is_default=True, is_active=True).first() or Shift.objects.filter(
        is_active=True
    ).first()


def calculate_attendance_metrics(
    *,
    attendance_date,
    check_in: datetime | None,
    check_out: datetime | None,
    shift: Shift | None,
    work_mode: str = "OFFICE",
) -> dict:
    is_late = False
    late_minutes = 0
    early_departure = False
    early_departure_minutes = 0
    working_hours = Decimal("0.00")
    status = "WFH" if work_mode == "WFH" else "PRESENT"

    tz = timezone.get_current_timezone()
    if check_in and shift:
        s_start = time.fromisoformat(shift.start_time) if isinstance(shift.start_time, str) else shift.start_time
        local_in = timezone.localtime(check_in, tz) if timezone.is_aware(check_in) else check_in
        shift_start = datetime.combine(attendance_date, s_start)
        if timezone.is_aware(local_in):
            shift_start = timezone.make_aware(shift_start, tz)
        grace_cutoff = shift_start + timedelta(minutes=shift.grace_period_minutes)
        if local_in > grace_cutoff:
            is_late = True
            late_minutes = int((local_in - shift_start).total_seconds() // 60)

    if check_in and check_out:
        if check_out < check_in:
            raise ValidationError("Check-out time cannot be earlier than check-in time.")
        seconds = (check_out - check_in).total_seconds()
        hours = Decimal(str(seconds / 3600)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        working_hours = max(hours, Decimal("0.00"))

        if shift:
            s_start = time.fromisoformat(shift.start_time) if isinstance(shift.start_time, str) else shift.start_time
            s_end = time.fromisoformat(shift.end_time) if isinstance(shift.end_time, str) else shift.end_time
            local_out = timezone.localtime(check_out, tz) if timezone.is_aware(check_out) else check_out
            shift_end = datetime.combine(attendance_date, s_end)
            if shift.is_night_shift and s_end <= s_start:
                shift_end += timedelta(days=1)
            if timezone.is_aware(local_out):
                shift_end = timezone.make_aware(shift_end, tz)
            if local_out < shift_end:
                early_departure = True
                early_departure_minutes = int((shift_end - local_out).total_seconds() // 60)

            if working_hours < shift.half_day_hours:
                status = "ABSENT" if working_hours < Decimal("1.00") else "HALF_DAY"
            elif working_hours < shift.full_day_hours and working_hours >= shift.half_day_hours:
                if work_mode != "WFH" and working_hours < (shift.full_day_hours - Decimal("1.50")):
                    status = "HALF_DAY"

    return {
        "is_late": is_late,
        "late_minutes": late_minutes,
        "early_departure": early_departure,
        "early_departure_minutes": early_departure_minutes,
        "working_hours": working_hours,
        "status": status,
    }


@transaction.atomic
def perform_check_in(
    employee: Employee,
    *,
    work_mode: str = "OFFICE",
    check_in_dt: datetime | None = None,
    notes: str = "",
) -> AttendanceRecord:
    now = check_in_dt or timezone.now()
    today = timezone.localdate(now) if timezone.is_aware(now) else now.date()
    existing = AttendanceRecord.objects.filter(employee=employee, date=today).first()
    if existing and existing.check_in and not existing.check_out:
        raise ValidationError("You are already checked in for today.")

    shift = _get_effective_shift(employee)

    # Allow resuming work after a break / early check-out
    if existing and existing.check_in and existing.check_out:
        tz = timezone.get_current_timezone()
        local_resume = timezone.localtime(now, tz) if timezone.is_aware(now) else now
        parsed = parse_attendance_sessions(existing)
        raw_sessions = [{"in": s["check_in"], "out": s["check_out"]} for s in parsed["sessions"]]
        raw_sessions.append({"in": now.isoformat(), "out": None})
        resume_note = f"Resumed from break at {local_resume.strftime('%H:%M')}"
        merged_notes = f"{parsed['clean_notes']}\n{resume_note}".strip()
        existing.work_mode = work_mode
        existing.check_out = None
        existing.early_departure = False
        existing.early_departure_minutes = 0
        existing.status = "WFH" if work_mode == "WFH" else "PRESENT"
        existing.notes = _dump_notes_with_sessions(merged_notes, raw_sessions)
        existing.save()
        return existing

    metrics = calculate_attendance_metrics(
        attendance_date=today,
        check_in=now,
        check_out=None,
        shift=shift,
        work_mode=work_mode,
    )
    initial_sessions = [{"in": now.isoformat(), "out": None}]
    stored_notes = _dump_notes_with_sessions(notes, initial_sessions)
    if existing:
        existing.shift = shift
        existing.work_mode = work_mode
        existing.check_in = now
        existing.status = metrics["status"]
        existing.is_late = metrics["is_late"]
        existing.late_minutes = metrics["late_minutes"]
        existing.notes = stored_notes
        existing.save()
        return existing

    return AttendanceRecord.objects.create(
        employee=employee,
        date=today,
        shift=shift,
        work_mode=work_mode,
        check_in=now,
        status=metrics["status"],
        is_late=metrics["is_late"],
        late_minutes=metrics["late_minutes"],
        notes=stored_notes,
    )


@transaction.atomic
def perform_check_out(
    employee: Employee,
    *,
    check_out_dt: datetime | None = None,
    notes: str = "",
) -> AttendanceRecord:
    now = check_out_dt or timezone.now()
    today = timezone.localdate(now) if timezone.is_aware(now) else now.date()
    record = AttendanceRecord.objects.filter(employee=employee, date=today).first()
    if not record or not record.check_in:
        raise ValidationError("No check-in record found for today.")
    if record.check_out:
        raise ValidationError("You have already checked out for today.")

    parsed = parse_attendance_sessions(record)
    raw_sessions = [{"in": s["check_in"], "out": s["check_out"]} for s in parsed["sessions"]]
    if raw_sessions and raw_sessions[-1]["out"] is None:
        raw_sessions[-1]["out"] = now.isoformat()
    else:
        raw_sessions.append({"in": record.check_in.isoformat(), "out": now.isoformat()})

    # Calculate true worked hours across all sessions (excluding break gaps)
    worked_seconds = 0.0
    for s in raw_sessions:
        if s.get("in") and s.get("out"):
            s_in = datetime.fromisoformat(s["in"])
            s_out = datetime.fromisoformat(s["out"])
            if s_out > s_in:
                worked_seconds += (s_out - s_in).total_seconds()
    actual_hours = Decimal(str(worked_seconds / 3600)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    shift = record.shift or _get_effective_shift(employee)
    metrics = calculate_attendance_metrics(
        attendance_date=today,
        check_in=record.check_in,
        check_out=now,
        shift=shift,
        work_mode=record.work_mode,
    )
    record.check_out = now
    record.working_hours = max(actual_hours, Decimal("0.00"))
    record.early_departure = metrics["early_departure"]
    record.early_departure_minutes = metrics["early_departure_minutes"]
    record.status = metrics["status"]
    merged_notes = f"{parsed['clean_notes']}\n{notes}".strip() if notes else parsed["clean_notes"]
    record.notes = _dump_notes_with_sessions(merged_notes, raw_sessions)
    record.save()
    return record


@transaction.atomic
def approve_correction_request(
    correction: AttendanceCorrectionRequest, *, reviewer, review_notes: str = "", request=None
) -> AttendanceCorrectionRequest:
    if correction.status != "PENDING":
        raise ValidationError("Only pending correction requests can be approved.")

    shift = _get_effective_shift(correction.employee)
    metrics = calculate_attendance_metrics(
        attendance_date=correction.date,
        check_in=correction.requested_check_in,
        check_out=correction.requested_check_out,
        shift=shift,
        work_mode=correction.requested_work_mode,
    )
    record, _ = AttendanceRecord.objects.update_or_create(
        employee=correction.employee,
        date=correction.date,
        defaults={
            "shift": shift,
            "work_mode": correction.requested_work_mode,
            "check_in": correction.requested_check_in,
            "check_out": correction.requested_check_out,
            "working_hours": metrics["working_hours"],
            "status": metrics["status"],
            "is_late": metrics["is_late"],
            "late_minutes": metrics["late_minutes"],
            "early_departure": metrics["early_departure"],
            "early_departure_minutes": metrics["early_departure_minutes"],
            "approved_by": reviewer,
            "notes": f"Correction approved: {correction.reason}",
        },
    )
    correction.attendance_record = record
    correction.status = "APPROVED"
    correction.reviewed_by = reviewer
    correction.reviewed_at = timezone.now()
    correction.review_notes = review_notes
    correction.save()

    log_audit_event(
        actor=reviewer,
        module="attendance",
        action="APPROVE",
        entity_type="AttendanceCorrectionRequest",
        entity_id=correction.id,
        description=f"Approved attendance correction for {correction.employee.employee_id} on {correction.date}",
        request=request,
    )
    return correction


@transaction.atomic
def reject_correction_request(
    correction: AttendanceCorrectionRequest, *, reviewer, review_notes: str = "", request=None
) -> AttendanceCorrectionRequest:
    if correction.status != "PENDING":
        raise ValidationError("Only pending correction requests can be rejected.")
    correction.status = "REJECTED"
    correction.reviewed_by = reviewer
    correction.reviewed_at = timezone.now()
    correction.review_notes = review_notes
    correction.save()
    log_audit_event(
        actor=reviewer,
        module="attendance",
        action="REJECT",
        entity_type="AttendanceCorrectionRequest",
        entity_id=correction.id,
        description=f"Rejected attendance correction for {correction.employee.employee_id} on {correction.date}",
        request=request,
    )
    return correction


@transaction.atomic
def review_wfh_request(
    wfh: WFHRequest, *, approve: bool, reviewer, review_notes: str = ""
) -> WFHRequest:
    if wfh.status != "PENDING":
        raise ValidationError("Only pending WFH requests can be reviewed.")
    wfh.status = "APPROVED" if approve else "REJECTED"
    wfh.reviewed_by = reviewer
    wfh.reviewed_at = timezone.now()
    wfh.review_notes = review_notes
    wfh.save()
    return wfh
