from datetime import datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from apps.audit.services import log_audit_event
from apps.employees.models import Employee
from apps.organization.models import Shift
from .models import AttendanceCorrectionRequest, AttendanceRecord, WFHRequest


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
    if existing and existing.check_in:
        raise ValidationError("You have already checked in for today.")

    shift = _get_effective_shift(employee)
    metrics = calculate_attendance_metrics(
        attendance_date=today,
        check_in=now,
        check_out=None,
        shift=shift,
        work_mode=work_mode,
    )
    if existing:
        existing.shift = shift
        existing.work_mode = work_mode
        existing.check_in = now
        existing.status = metrics["status"]
        existing.is_late = metrics["is_late"]
        existing.late_minutes = metrics["late_minutes"]
        if notes:
            existing.notes = notes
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
        notes=notes,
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

    shift = record.shift or _get_effective_shift(employee)
    metrics = calculate_attendance_metrics(
        attendance_date=today,
        check_in=record.check_in,
        check_out=now,
        shift=shift,
        work_mode=record.work_mode,
    )
    record.check_out = now
    record.working_hours = metrics["working_hours"]
    record.early_departure = metrics["early_departure"]
    record.early_departure_minutes = metrics["early_departure_minutes"]
    record.status = metrics["status"]
    if notes:
        record.notes = f"{record.notes}\n{notes}".strip()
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
