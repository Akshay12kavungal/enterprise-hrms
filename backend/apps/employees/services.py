import re
from django.db import transaction
from apps.accounts.models import Role, User, UserRole
from apps.audit.services import log_audit_event
from apps.organization.models import CompanySettings
from .models import Employee, EmployeeSensitiveProfile, EmploymentHistory


def generate_next_employee_id() -> str:
    settings_obj = CompanySettings.get_solo()
    prefix = settings_obj.employee_id_prefix or "EMP"
    padding = settings_obj.employee_id_padding or 4
    pattern = re.compile(rf"^{re.escape(prefix)}-?(\d+)$")
    max_num = 0
    for code in Employee.objects.values_list("employee_id", flat=True):
        m = pattern.match(code)
        if m:
            max_num = max(max_num, int(m.group(1)))
    return f"{prefix}-{max_num + 1:0{padding}d}"


@transaction.atomic
def create_employee_with_account(
    *,
    validated_data: dict,
    create_user_account: bool = True,
    initial_password: str | None = None,
    role_codes: list[str] | None = None,
    actor=None,
    request=None,
) -> Employee:
    if not validated_data.get("employee_id"):
        validated_data["employee_id"] = generate_next_employee_id()

    user = validated_data.get("user")
    if not user and create_user_account:
        work_email = validated_data["work_email"].strip().lower()
        user, created = User.objects.get_or_create(
            email=work_email,
            defaults={
                "first_name": validated_data["first_name"],
                "last_name": validated_data["last_name"],
                "phone": validated_data.get("phone", ""),
                "must_change_password": True,
            },
        )
        if created:
            user.set_password(initial_password or "Welcome@123")
            user.save(update_fields=["password"])
        for code in (role_codes or [Role.EMPLOYEE]):
            role = Role.objects.filter(code=code).first()
            if role:
                UserRole.objects.get_or_create(user=user, role=role)
        validated_data["user"] = user

    employee = Employee.objects.create(**validated_data)
    EmployeeSensitiveProfile.objects.get_or_create(employee=employee)

    EmploymentHistory.objects.create(
        employee=employee,
        event_type="JOINED",
        effective_date=employee.joining_date,
        new_department=employee.department.name if employee.department else "",
        new_designation=employee.designation.title if employee.designation else "",
        new_location=employee.work_location.name if employee.work_location else "",
        notes="Initial joining record",
        recorded_by=actor if (actor and actor.is_authenticated) else None,
    )

    log_audit_event(
        actor=actor,
        module="employees",
        action="CREATE",
        entity_type="Employee",
        entity_id=employee.id,
        description=f"Created employee {employee.employee_id} ({employee.full_name})",
        request=request,
    )
    return employee


@transaction.atomic
def record_employee_change(
    employee: Employee,
    *,
    event_type: str,
    effective_date,
    new_department=None,
    new_designation=None,
    new_location=None,
    new_status: str | None = None,
    notes: str = "",
    actor=None,
    request=None,
) -> EmploymentHistory:
    prev_dept = employee.department.name if employee.department else ""
    prev_desig = employee.designation.title if employee.designation else ""
    prev_loc = employee.work_location.name if employee.work_location else ""

    if new_department is not None:
        employee.department = new_department
    if new_designation is not None:
        employee.designation = new_designation
    if new_location is not None:
        employee.work_location = new_location
    if new_status:
        employee.status = new_status
    employee.save()

    history = EmploymentHistory.objects.create(
        employee=employee,
        event_type=event_type,
        effective_date=effective_date,
        previous_department=prev_dept,
        new_department=employee.department.name if employee.department else "",
        previous_designation=prev_desig,
        new_designation=employee.designation.title if employee.designation else "",
        previous_location=prev_loc,
        new_location=employee.work_location.name if employee.work_location else "",
        notes=notes,
        recorded_by=actor if (actor and actor.is_authenticated) else None,
    )
    log_audit_event(
        actor=actor,
        module="employees",
        action="UPDATE",
        entity_type="Employee",
        entity_id=employee.id,
        description=f"Recorded {event_type} for {employee.employee_id}",
        request=request,
    )
    return history
