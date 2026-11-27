from datetime import date
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from apps.audit.services import log_audit_event
from apps.employees.services import create_employee_with_account
from apps.onboarding.services import create_default_onboarding_checklist
from .models import Candidate


@transaction.atomic
def convert_candidate_to_employee(
    candidate: Candidate,
    *,
    joining_date=None,
    work_email: str | None = None,
    reporting_manager=None,
    actor=None,
    request=None,
):
    if candidate.converted_employee:
        raise ValidationError("Candidate has already been converted to an employee.")

    job = candidate.job_opening
    offer = getattr(candidate, "offer_letter", None)
    eff_joining = joining_date or (offer.joining_date if offer else timezone.localdate())
    if isinstance(eff_joining, str):
        eff_joining = date.fromisoformat(eff_joining)
    email = (work_email or candidate.email).strip().lower()

    emp_data = {
        "first_name": candidate.first_name,
        "last_name": candidate.last_name,
        "work_email": email,
        "personal_email": candidate.email,
        "phone": candidate.phone,
        "department": job.department,
        "designation": (offer.designation if offer and offer.designation else job.designation),
        "work_location": (offer.work_location if offer and offer.work_location else job.work_location),
        "reporting_manager": reporting_manager or job.hiring_manager,
        "employment_type": job.employment_type,
        "status": "PROBATION",
        "joining_date": eff_joining,
    }
    employee = create_employee_with_account(
        validated_data=emp_data,
        create_user_account=True,
        actor=actor,
        request=request,
    )
    candidate.stage = "HIRED"
    candidate.converted_employee = employee
    candidate.save(update_fields=["stage", "converted_employee"])

    checklist = create_default_onboarding_checklist(employee, actor=actor)
    log_audit_event(
        actor=actor,
        module="recruitment",
        action="CREATE",
        entity_type="Employee",
        entity_id=employee.id,
        description=f"Converted candidate {candidate.full_name} to employee {employee.employee_id}",
        request=request,
    )
    return employee, checklist
