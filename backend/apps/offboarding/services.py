from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from apps.assets.models import AssetAssignment
from apps.audit.services import log_audit_event
from apps.employees.services import record_employee_change
from .models import ExitChecklistItem, Resignation

DEFAULT_EXIT_ITEMS = [
    ("Complete Knowledge Transfer & Code/Doc Handover", "Engineering / Manager"),
    ("Return Company Laptop, Monitor & Access Cards", "IT / Assets"),
    ("Clear Expense Reimbursements & Advances", "Finance / Payroll"),
    ("Complete Exit Interview", "HR"),
    ("Revoke Email, VPN & Cloud Access & Deactivate Account", "IT / Super Admin"),
]


@transaction.atomic
def hr_approve_resignation(resignation: Resignation, *, hr_user, last_working_day=None, request=None):
    resignation.status = "HR_APPROVED"
    resignation.hr_approved_by = hr_user
    resignation.hr_approved_at = timezone.now()
    resignation.approved_last_working_day = last_working_day or resignation.proposed_last_working_day
    resignation.save()

    if not resignation.checklist_items.exists():
        for title, owner in DEFAULT_EXIT_ITEMS:
            ExitChecklistItem.objects.create(
                resignation=resignation, title=title, department_owner=owner
            )

    record_employee_change(
        resignation.employee,
        event_type="RESIGNATION",
        effective_date=resignation.resignation_date,
        new_status="NOTICE_PERIOD",
        notes=f"Resignation approved. LWD: {resignation.approved_last_working_day}",
        actor=hr_user,
        request=request,
    )
    return resignation


@transaction.atomic
def complete_employee_exit(resignation: Resignation, *, hr_user, request=None):
    unreturned_assets = AssetAssignment.objects.filter(
        employee=resignation.employee, status="ASSIGNED"
    ).count()
    if unreturned_assets > 0:
        raise ValidationError(
            f"Employee still holds {unreturned_assets} assigned asset(s). Return all assets before completing exit."
        )

    resignation.status = "COMPLETED"
    resignation.save(update_fields=["status"])

    emp = resignation.employee
    emp.exit_date = resignation.approved_last_working_day or resignation.proposed_last_working_day
    emp.status = "RESIGNED"
    emp.save(update_fields=["exit_date", "status"])

    if emp.user:
        emp.user.is_active = False
        emp.user.save(update_fields=["is_active"])

    record_employee_change(
        emp,
        event_type="EXIT",
        effective_date=emp.exit_date,
        new_status="RESIGNED",
        notes="Exit completed and user account deactivated",
        actor=hr_user,
        request=request,
    )
    log_audit_event(
        actor=hr_user,
        module="offboarding",
        action="STATUS_CHANGE",
        entity_type="Resignation",
        entity_id=resignation.id,
        description=f"Completed exit and deactivated account for {emp.employee_id}",
        request=request,
    )
    return resignation
