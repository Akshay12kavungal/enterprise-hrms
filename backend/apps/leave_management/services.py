from datetime import date, timedelta
from decimal import Decimal
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from apps.audit.services import log_audit_event
from apps.employees.models import Employee
from apps.organization.models import CompanySettings, Holiday
from .models import LeaveAuditLog, LeaveBalance, LeavePolicy, LeaveRequest, LeaveType


def calculate_leave_days(
    employee: Employee, start_date: date, end_date: date, is_half_day: bool = False
) -> Decimal:
    if end_date < start_date:
        raise ValidationError("End date must be on or after start date.")
    if is_half_day and start_date != end_date:
        raise ValidationError("Half-day leave can only be applied for a single date.")

    settings_obj = CompanySettings.get_solo()
    weekly_offs = set(settings_obj.weekly_off_days or [5, 6])

    holiday_qs = Holiday.objects.filter(
        date__gte=start_date, date__lte=end_date, is_active=True
    ).filter(Q(location__isnull=True) | Q(location=employee.work_location))
    holiday_dates = set(holiday_qs.values_list("date", flat=True))

    working_days_count = 0
    curr = start_date
    while curr <= end_date:
        if curr.weekday() not in weekly_offs and curr not in holiday_dates:
            working_days_count += 1
        curr += timedelta(days=1)

    if working_days_count == 0:
        raise ValidationError(
            "Selected dates fall entirely on holidays or weekly offs."
        )

    if is_half_day:
        return Decimal("0.50")
    return Decimal(str(working_days_count)).quantize(Decimal("0.01"))


def get_or_initialize_balance(employee: Employee, leave_type: LeaveType, year: int) -> LeaveBalance:
    balance, created = LeaveBalance.objects.get_or_create(
        employee=employee,
        leave_type=leave_type,
        year=year,
    )
    if created:
        policy = LeavePolicy.objects.filter(leave_type=leave_type, is_active=True).first()
        if policy and policy.accrual_frequency == "ANNUAL":
            balance.allocated = policy.annual_quota
            balance.save(update_fields=["allocated"])
    return balance


@transaction.atomic
def apply_for_leave(
    *,
    employee: Employee,
    leave_type: LeaveType,
    start_date: date,
    end_date: date,
    is_half_day: bool = False,
    half_day_session: str = "",
    reason: str,
    actor=None,
    request=None,
) -> LeaveRequest:
    if not leave_type.is_active:
        raise ValidationError("Selected leave type is currently inactive.")
    if is_half_day and not leave_type.allow_half_day:
        raise ValidationError(f"Half-day leave is not allowed for {leave_type.name}.")

    policy = LeavePolicy.objects.filter(leave_type=leave_type, is_active=True).first()
    if policy:
        if (
            policy.applicable_employment_types
            and employee.employment_type not in policy.applicable_employment_types
        ):
            raise ValidationError(
                f"{leave_type.name} is not applicable for {employee.employment_type} employees."
            )
        days_since_join = (start_date - employee.joining_date).days
        if days_since_join < policy.applicable_after_days:
            raise ValidationError(
                f"{leave_type.name} is eligible after {policy.applicable_after_days} days from joining."
            )

    total_days = calculate_leave_days(employee, start_date, end_date, is_half_day=is_half_day)
    if leave_type.max_consecutive_days and total_days > leave_type.max_consecutive_days:
        raise ValidationError(
            f"Cannot request more than {leave_type.max_consecutive_days} consecutive days for {leave_type.name}."
        )

    # Check overlapping pending/approved requests
    overlap = LeaveRequest.objects.filter(
        employee=employee,
        status__in=["PENDING", "APPROVED"],
        start_date__lte=end_date,
        end_date__gte=start_date,
    ).exists()
    if overlap:
        raise ValidationError("You already have a pending or approved leave overlapping these dates.")

    year = start_date.year
    balance = get_or_initialize_balance(employee, leave_type, year)
    balance = LeaveBalance.objects.select_for_update().get(pk=balance.pk)

    if leave_type.is_paid and not leave_type.allow_negative_balance:
        if balance.available < total_days:
            raise ValidationError(
                f"Insufficient {leave_type.name} balance. Available: {balance.available}, Requested: {total_days}."
            )

    initial_status = "PENDING" if leave_type.requires_approval else "APPROVED"
    if initial_status == "PENDING":
        balance.pending += total_days
    else:
        balance.used += total_days
    balance.save(update_fields=["pending", "used", "updated_at"])

    leave_req = LeaveRequest.objects.create(
        employee=employee,
        leave_type=leave_type,
        start_date=start_date,
        end_date=end_date,
        is_half_day=is_half_day,
        half_day_session=half_day_session if is_half_day else "",
        total_days=total_days,
        reason=reason,
        status=initial_status,
    )
    LeaveAuditLog.objects.create(
        leave_request=leave_req,
        action="APPLIED",
        actor=actor if (actor and actor.is_authenticated) else None,
        previous_status="",
        new_status=initial_status,
        notes=reason,
    )
    log_audit_event(
        actor=actor,
        module="leave",
        action="CREATE",
        entity_type="LeaveRequest",
        entity_id=leave_req.id,
        description=f"{employee.employee_id} applied for {total_days}d {leave_type.code} ({start_date} to {end_date})",
        request=request,
    )
    return leave_req


def _adjust_balance_on_transition(leave_req: LeaveRequest, old_status: str, new_status: str):
    balance = get_or_initialize_balance(leave_req.employee, leave_req.leave_type, leave_req.start_date.year)
    balance = LeaveBalance.objects.select_for_update().get(pk=balance.pk)
    days = leave_req.total_days

    if old_status == "PENDING":
        balance.pending = max(Decimal("0.00"), balance.pending - days)
    elif old_status == "APPROVED":
        balance.used = max(Decimal("0.00"), balance.used - days)

    if new_status == "PENDING":
        balance.pending += days
    elif new_status == "APPROVED":
        if leave_req.leave_type.is_paid and not leave_req.leave_type.allow_negative_balance:
            if balance.available < days:
                raise ValidationError(
                    f"Insufficient {leave_req.leave_type.name} balance for approval."
                )
        balance.used += days

    balance.save(update_fields=["pending", "used", "updated_at"])


@transaction.atomic
def approve_leave_request(leave_req: LeaveRequest, *, reviewer, review_notes: str = "", request=None):
    if leave_req.status != "PENDING":
        raise ValidationError("Only pending leave requests can be approved.")
    _adjust_balance_on_transition(leave_req, "PENDING", "APPROVED")
    leave_req.status = "APPROVED"
    leave_req.reviewed_by = reviewer
    leave_req.reviewed_at = timezone.now()
    leave_req.review_notes = review_notes
    leave_req.save()

    LeaveAuditLog.objects.create(
        leave_request=leave_req,
        action="APPROVED",
        actor=reviewer,
        previous_status="PENDING",
        new_status="APPROVED",
        notes=review_notes,
    )
    log_audit_event(
        actor=reviewer,
        module="leave",
        action="APPROVE",
        entity_type="LeaveRequest",
        entity_id=leave_req.id,
        description=f"Approved {leave_req.employee.employee_id} leave #{leave_req.id}",
        request=request,
    )
    return leave_req


@transaction.atomic
def reject_leave_request(leave_req: LeaveRequest, *, reviewer, review_notes: str = "", request=None):
    if leave_req.status != "PENDING":
        raise ValidationError("Only pending leave requests can be rejected.")
    _adjust_balance_on_transition(leave_req, "PENDING", "REJECTED")
    leave_req.status = "REJECTED"
    leave_req.reviewed_by = reviewer
    leave_req.reviewed_at = timezone.now()
    leave_req.review_notes = review_notes
    leave_req.save()

    LeaveAuditLog.objects.create(
        leave_request=leave_req,
        action="REJECTED",
        actor=reviewer,
        previous_status="PENDING",
        new_status="REJECTED",
        notes=review_notes,
    )
    log_audit_event(
        actor=reviewer,
        module="leave",
        action="REJECT",
        entity_type="LeaveRequest",
        entity_id=leave_req.id,
        description=f"Rejected {leave_req.employee.employee_id} leave #{leave_req.id}",
        request=request,
    )
    return leave_req


@transaction.atomic
def cancel_leave_request(leave_req: LeaveRequest, *, actor, reason: str = "", request=None):
    if leave_req.status not in ("PENDING", "APPROVED"):
        raise ValidationError("Only pending or approved leave requests can be cancelled.")
    old_status = leave_req.status
    _adjust_balance_on_transition(leave_req, old_status, "CANCELLED")
    leave_req.status = "CANCELLED"
    leave_req.save()

    LeaveAuditLog.objects.create(
        leave_request=leave_req,
        action="CANCELLED",
        actor=actor,
        previous_status=old_status,
        new_status="CANCELLED",
        notes=reason,
    )
    log_audit_event(
        actor=actor,
        module="leave",
        action="UPDATE",
        entity_type="LeaveRequest",
        entity_id=leave_req.id,
        description=f"Cancelled leave #{leave_req.id}",
        request=request,
    )
    return leave_req


@transaction.atomic
def hr_override_leave_request(
    leave_req: LeaveRequest, *, hr_user, new_status: str, override_reason: str, request=None
):
    if not override_reason:
        raise ValidationError("Override reason is required for HR leave overrides.")
    if new_status not in ("APPROVED", "REJECTED", "CANCELLED"):
        raise ValidationError("Invalid target status for HR override.")
    old_status = leave_req.status
    if old_status == new_status:
        raise ValidationError(f"Leave request is already {new_status}.")

    _adjust_balance_on_transition(leave_req, old_status, new_status)
    leave_req.status = new_status
    leave_req.reviewed_by = hr_user
    leave_req.reviewed_at = timezone.now()
    leave_req.is_hr_override = True
    leave_req.override_reason = override_reason
    leave_req.save()

    LeaveAuditLog.objects.create(
        leave_request=leave_req,
        action="HR_OVERRIDE",
        actor=hr_user,
        previous_status=old_status,
        new_status=new_status,
        notes=override_reason,
    )
    log_audit_event(
        actor=hr_user,
        module="leave",
        action="OVERRIDE",
        entity_type="LeaveRequest",
        entity_id=leave_req.id,
        description=f"HR override on leave #{leave_req.id}: {old_status} -> {new_status} ({override_reason})",
        request=request,
    )
    return leave_req


@transaction.atomic
def run_leave_accrual(year: int | None = None) -> int:
    target_year = year or timezone.localdate().year
    active_employees = Employee.objects.filter(status__in=["ACTIVE", "PROBATION", "NOTICE_PERIOD"])
    policies = LeavePolicy.objects.select_related("leave_type").filter(is_active=True)
    updated_count = 0

    for emp in active_employees:
        for policy in policies:
            if (
                policy.applicable_employment_types
                and emp.employment_type not in policy.applicable_employment_types
            ):
                continue
            balance, _ = LeaveBalance.objects.get_or_create(
                employee=emp, leave_type=policy.leave_type, year=target_year
            )
            if policy.accrual_frequency == "ANNUAL":
                balance.allocated = policy.annual_quota
            else:
                new_total = min(policy.annual_quota, balance.allocated + policy.accrual_amount)
                balance.allocated = new_total

            # Carry forward from previous year if applicable and not already carried
            if policy.max_carry_forward > 0 and balance.carried_forward == Decimal("0.00"):
                prev = LeaveBalance.objects.filter(
                    employee=emp, leave_type=policy.leave_type, year=target_year - 1
                ).first()
                if prev and prev.available > 0:
                    balance.carried_forward = min(policy.max_carry_forward, prev.available)

            balance.save()
            updated_count += 1
    return updated_count
