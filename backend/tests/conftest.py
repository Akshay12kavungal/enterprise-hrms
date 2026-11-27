import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from apps.accounts.models import Role
from apps.accounts.services import ensure_default_roles_and_permissions, set_user_roles
from apps.employees.services import create_employee_with_account
from apps.organization.models import CompanySettings, Department, Designation, Shift, WorkLocation

User = get_user_model()


@pytest.fixture
def seed_base(db):
    ensure_default_roles_and_permissions()
    CompanySettings.get_solo()
    dept = Department.objects.create(name="Engineering", code="ENG")
    desig = Designation.objects.create(title="Software Engineer", code="SE", level=3, department=dept)
    loc = WorkLocation.objects.create(name="Bengaluru", code="BLR", city="Bengaluru")
    shift = Shift.objects.create(
        name="General", code="GEN", start_time="09:30:00", end_time="18:30:00", grace_period_minutes=15, is_default=True
    )
    return {"dept": dept, "desig": desig, "loc": loc, "shift": shift}


@pytest.fixture
def role_users(seed_base):
    from datetime import date

    hr_emp = create_employee_with_account(
        validated_data={
            "first_name": "Priya",
            "last_name": "HR",
            "work_email": "hr@test.local",
            "department": seed_base["dept"],
            "designation": seed_base["desig"],
            "work_location": seed_base["loc"],
            "shift": seed_base["shift"],
            "joining_date": date(2023, 1, 1),
        },
        initial_password="Password@123",
        role_codes=[Role.HR_ADMIN, Role.EMPLOYEE],
    )
    payroll_emp = create_employee_with_account(
        validated_data={
            "first_name": "Rohan",
            "last_name": "Payroll",
            "work_email": "payroll@test.local",
            "department": seed_base["dept"],
            "designation": seed_base["desig"],
            "work_location": seed_base["loc"],
            "shift": seed_base["shift"],
            "joining_date": date(2023, 1, 1),
        },
        initial_password="Password@123",
        role_codes=[Role.PAYROLL_ADMIN, Role.EMPLOYEE],
    )
    mgr_emp = create_employee_with_account(
        validated_data={
            "first_name": "Kavita",
            "last_name": "Manager",
            "work_email": "manager@test.local",
            "department": seed_base["dept"],
            "designation": seed_base["desig"],
            "work_location": seed_base["loc"],
            "shift": seed_base["shift"],
            "joining_date": date(2023, 1, 1),
        },
        initial_password="Password@123",
        role_codes=[Role.MANAGER, Role.EMPLOYEE],
    )
    emp = create_employee_with_account(
        validated_data={
            "first_name": "Sid",
            "last_name": "Dev",
            "work_email": "emp@test.local",
            "department": seed_base["dept"],
            "designation": seed_base["desig"],
            "reporting_manager": mgr_emp,
            "work_location": seed_base["loc"],
            "shift": seed_base["shift"],
            "joining_date": date(2024, 1, 1),
        },
        initial_password="Password@123",
        role_codes=[Role.EMPLOYEE],
    )
    peer_emp = create_employee_with_account(
        validated_data={
            "first_name": "Peer",
            "last_name": "Other",
            "work_email": "peer@test.local",
            "department": seed_base["dept"],
            "designation": seed_base["desig"],
            "work_location": seed_base["loc"],
            "shift": seed_base["shift"],
            "joining_date": date(2024, 1, 1),
        },
        initial_password="Password@123",
        role_codes=[Role.EMPLOYEE],
    )
    super_user = User.objects.create_superuser(email="super@test.local", password="Password@123", first_name="Super")
    set_user_roles(super_user, [Role.SUPER_ADMIN])

    return {
        "super": super_user,
        "hr": hr_emp,
        "payroll": payroll_emp,
        "manager": mgr_emp,
        "employee": emp,
        "peer": peer_emp,
    }


def auth_client(user) -> APIClient:
    client = APIClient()
    client.force_authenticate(user=user)
    return client
