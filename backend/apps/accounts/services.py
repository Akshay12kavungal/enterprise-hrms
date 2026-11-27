from datetime import timedelta
from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone
from apps.audit.services import log_audit_event
from .models import PasswordResetToken, Permission, Role, User, UserRole

DEFAULT_PERMISSIONS = [
    ("employees.view_directory", "View Employee Directory", "employees"),
    ("employees.manage", "Create and Edit Employees", "employees"),
    ("employees.view_sensitive", "View Sensitive KYC & Bank Details", "employees"),
    ("organization.manage", "Manage Company & Org Structure", "organization"),
    ("attendance.self", "Self Check-in & Corrections", "attendance"),
    ("attendance.manage", "Manage All Attendance", "attendance"),
    ("attendance.approve_team", "Approve Team Attendance", "attendance"),
    ("leave.apply", "Apply for Leave", "leave"),
    ("leave.approve_team", "Approve Team Leave", "leave"),
    ("leave.override", "HR Leave Override & Policies", "leave"),
    ("payroll.view_self", "View Own Payslips", "payroll"),
    ("payroll.manage", "Manage Salary & Process Payroll", "payroll"),
    ("recruitment.manage", "Manage Recruitment & Onboarding", "recruitment"),
    ("performance.manage", "Manage Performance Cycles & Reviews", "performance"),
    ("assets.manage", "Manage Company Assets", "assets"),
    ("projects.manage", "Manage Projects & Timesheets", "projects"),
    ("offboarding.manage", "Manage Exits & F&F", "offboarding"),
    ("reports.view", "View & Export Reports", "reports"),
    ("system.manage_users", "Manage Users, Roles & Settings", "accounts"),
    ("audit.view", "View Audit Logs", "audit"),
]

ROLE_PERMISSION_MAP = {
    Role.SUPER_ADMIN: [p[0] for p in DEFAULT_PERMISSIONS],
    Role.HR_ADMIN: [
        "employees.view_directory",
        "employees.manage",
        "employees.view_sensitive",
        "organization.manage",
        "attendance.self",
        "attendance.manage",
        "attendance.approve_team",
        "leave.apply",
        "leave.approve_team",
        "leave.override",
        "payroll.view_self",
        "recruitment.manage",
        "performance.manage",
        "assets.manage",
        "offboarding.manage",
        "reports.view",
        "audit.view",
    ],
    Role.PAYROLL_ADMIN: [
        "employees.view_directory",
        "employees.view_sensitive",
        "attendance.self",
        "leave.apply",
        "payroll.view_self",
        "payroll.manage",
        "offboarding.manage",
        "reports.view",
        "audit.view",
    ],
    Role.MANAGER: [
        "employees.view_directory",
        "attendance.self",
        "attendance.approve_team",
        "leave.apply",
        "leave.approve_team",
        "payroll.view_self",
        "performance.manage",
        "projects.manage",
        "reports.view",
    ],
    Role.EMPLOYEE: [
        "employees.view_directory",
        "attendance.self",
        "leave.apply",
        "payroll.view_self",
    ],
}


@transaction.atomic
def ensure_default_roles_and_permissions():
    perms_by_code = {}
    for code, name, module in DEFAULT_PERMISSIONS:
        perm, _ = Permission.objects.get_or_create(
            code=code, defaults={"name": name, "module": module}
        )
        perms_by_code[code] = perm

    roles_by_code = {}
    for code, name in Role.DEFAULT_ROLES:
        role, _ = Role.objects.get_or_create(
            code=code, defaults={"name": name, "is_system": True}
        )
        perm_codes = ROLE_PERMISSION_MAP.get(code, [])
        role.permissions.set([perms_by_code[c] for c in perm_codes if c in perms_by_code])
        roles_by_code[code] = role
    return roles_by_code


@transaction.atomic
def set_user_roles(user: User, role_codes: list[str], actor=None, request=None):
    roles = list(Role.objects.filter(code__in=role_codes))
    if len(roles) != len(set(role_codes)):
        found = {r.code for r in roles}
        missing = set(role_codes) - found
        raise ValueError(f"Unknown role codes: {', '.join(sorted(missing))}")
    UserRole.objects.filter(user=user).delete()
    for role in roles:
        UserRole.objects.create(user=user, role=role)
    log_audit_event(
        actor=actor,
        module="accounts",
        action="UPDATE",
        entity_type="User",
        entity_id=user.id,
        description=f"Updated roles for {user.email} to {sorted(role_codes)}",
        metadata={"roles": sorted(role_codes)},
        request=request,
    )
    return user


def create_password_reset_token(user: User) -> PasswordResetToken:
    token_obj = PasswordResetToken.objects.create(
        user=user,
        expires_at=timezone.now() + timedelta(hours=2),
    )
    reset_url = f"{settings.FRONTEND_URL}/reset-password?token={token_obj.token}"
    send_mail(
        subject="HRMS Password Reset Request",
        message=f"Hello {user.full_name},\n\nReset your password using this link: {reset_url}\nOr use token: {token_obj.token}\nThis link expires in 2 hours.",
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        fail_silently=True,
    )
    return token_obj
