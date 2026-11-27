from rest_framework.permissions import SAFE_METHODS, BasePermission

ROLE_SUPER_ADMIN = "SUPER_ADMIN"
ROLE_HR_ADMIN = "HR_ADMIN"
ROLE_PAYROLL_ADMIN = "PAYROLL_ADMIN"
ROLE_MANAGER = "MANAGER"
ROLE_EMPLOYEE = "EMPLOYEE"


class IsSuperAdmin(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.has_role(ROLE_SUPER_ADMIN))


class IsHRAdmin(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN)
        )


class IsPayrollAdmin(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.has_role(ROLE_SUPER_ADMIN, ROLE_PAYROLL_ADMIN)
        )


class IsHRorPayrollAdmin(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_PAYROLL_ADMIN)
        )


class IsManagerOrAbove(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_MANAGER)
        )


class ReadOnlyOrHRAdmin(BasePermission):
    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if request.method in SAFE_METHODS:
            return True
        return request.user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN)


class ReadOnlyOrPayrollAdmin(BasePermission):
    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if request.method in SAFE_METHODS:
            return request.user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_PAYROLL_ADMIN)
        return request.user.has_role(ROLE_SUPER_ADMIN, ROLE_PAYROLL_ADMIN)


def get_employee_for_user(user):
    if not user or not user.is_authenticated:
        return None
    return getattr(user, "employee_profile", None)


def is_manager_of_employee(user, target_employee) -> bool:
    manager_emp = get_employee_for_user(user)
    if not manager_emp or not target_employee:
        return False
    return target_employee.reporting_manager_id == manager_emp.id
