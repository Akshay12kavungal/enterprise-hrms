import pytest
from rest_framework.test import APIClient
from apps.accounts.models import PasswordResetToken
from .conftest import auth_client


@pytest.mark.django_db
def test_login_logout_and_password_flow(role_users):
    client = APIClient()
    res = client.post("/api/v1/auth/login/", {"email": "emp@test.local", "password": "Password@123"})
    assert res.status_code == 200
    assert "access" in res.data and "refresh" in res.data
    assert "EMPLOYEE" in res.data["user"]["role_codes"]

    # Me endpoint
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {res.data['access']}")
    me = client.get("/api/v1/auth/me/")
    assert me.status_code == 200
    assert me.data["email"] == "emp@test.local"

    # Change password
    chg = client.post(
        "/api/v1/auth/change-password/",
        {"current_password": "Password@123", "new_password": "NewPassword@456"},
    )
    assert chg.status_code == 200

    # Logout blacklists refresh token
    out = client.post("/api/v1/auth/logout/", {"refresh": res.data["refresh"]})
    assert out.status_code == 200

    # Password reset flow
    reset_req = client.post("/api/v1/auth/password-reset/", {"email": "emp@test.local"})
    assert reset_req.status_code == 200
    token_obj = PasswordResetToken.objects.get(user=role_users["employee"].user)
    confirm = client.post(
        "/api/v1/auth/password-reset/confirm/",
        {"token": str(token_obj.token), "new_password": "ResetPass@789"},
    )
    assert confirm.status_code == 200


@pytest.mark.django_db
def test_employee_sensitive_data_and_document_protection(role_users, seed_base):
    emp = role_users["employee"]
    hr = role_users["hr"]
    payroll = role_users["payroll"]
    mgr = role_users["manager"]
    peer = role_users["peer"]

    # HR/Payroll can view & update sensitive profile
    res_hr = auth_client(payroll.user).patch(
        f"/api/v1/employees/{emp.id}/sensitive/",
        {"pan_number": "ABCDE9999K", "bank_account_number": "1234567890"},
    )
    assert res_hr.status_code == 200

    # Self sees masked sensitive profile by default; reveal=true returns full values (audited)
    res_self = auth_client(emp.user).get(f"/api/v1/employees/{emp.id}/sensitive/")
    assert res_self.status_code == 200
    assert res_self.data["pan_number"] == "******999K"
    assert res_self.data["bank_account_number"] == "******7890"

    res_reveal = auth_client(emp.user).get(f"/api/v1/employees/{emp.id}/sensitive/?reveal=true")
    assert res_reveal.status_code == 200
    assert res_reveal.data["pan_number"] == "ABCDE9999K"
    assert res_reveal.data["bank_account_number"] == "1234567890"

    # PATCHing masked placeholders does not overwrite stored values
    auth_client(payroll.user).patch(
        f"/api/v1/employees/{emp.id}/sensitive/",
        {"pan_number": "******999K", "bank_name": "HDFC"},
    )
    res_after = auth_client(emp.user).get(f"/api/v1/employees/{emp.id}/sensitive/?reveal=true")
    assert res_after.data["pan_number"] == "ABCDE9999K"
    assert res_after.data["bank_name"] == "HDFC"

    # Manager and Peer CANNOT view sensitive profile or documents
    assert auth_client(mgr.user).get(f"/api/v1/employees/{emp.id}/sensitive/").status_code == 403
    assert auth_client(peer.user).get(f"/api/v1/employees/{emp.id}/sensitive/").status_code == 403
    assert auth_client(peer.user).get(f"/api/v1/employees/{emp.id}/documents/").status_code == 403

    # Employee cannot create another employee; HR can with auto-ID generation
    create_denied = auth_client(emp.user).post(
        "/api/v1/employees/",
        {"first_name": "New", "last_name": "Hire", "work_email": "nh@test.local", "joining_date": "2026-01-01"},
    )
    assert create_denied.status_code == 403

    create_ok = auth_client(hr.user).post(
        "/api/v1/employees/",
        {
            "first_name": "New",
            "last_name": "Hire",
            "work_email": "nh@test.local",
            "department": seed_base["dept"].id,
            "joining_date": "2026-01-01",
        },
    )
    assert create_ok.status_code == 201
    assert create_ok.data["employee_id"].startswith("EMP-")

    # Super Admin can deactivate user, blocking login
    deact = auth_client(role_users["super"]).post(f"/api/v1/users/{peer.user.id}/deactivate/")
    assert deact.status_code == 200
    assert deact.data["is_active"] is False
    login_blocked = APIClient().post("/api/v1/auth/login/", {"email": "peer@test.local", "password": "Password@123"})
    assert login_blocked.status_code == 400
