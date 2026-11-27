from datetime import date, datetime, timedelta
from decimal import Decimal
import pytest
from django.utils import timezone
from apps.attendance.services import perform_check_in, perform_check_out
from apps.leave_management.models import LeaveBalance, LeavePolicy, LeaveType
from apps.organization.models import Holiday
from .conftest import auth_client


@pytest.mark.django_db
def test_attendance_checkin_checkout_late_and_correction_workflow(role_users):
    emp = role_users["employee"]
    mgr = role_users["manager"]

    tz = timezone.get_current_timezone()
    check_in_dt = timezone.make_aware(datetime(2026, 6, 10, 10, 5), tz)  # > 09:30 + 15m grace
    check_out_dt = timezone.make_aware(datetime(2026, 6, 10, 18, 35), tz)

    rec = perform_check_in(emp, work_mode="WFH", check_in_dt=check_in_dt)
    assert rec.is_late is True
    assert rec.late_minutes == 35
    assert rec.work_mode == "WFH"

    rec = perform_check_out(emp, check_out_dt=check_out_dt)
    assert rec.working_hours == Decimal("8.50")
    assert rec.status == "WFH"

    # Correction request & manager approval
    corr_res = auth_client(emp.user).post(
        "/api/v1/attendance/corrections/",
        {
            "date": "2026-06-11",
            "requested_check_in": "2026-06-11T09:30:00Z",
            "requested_check_out": "2026-06-11T18:30:00Z",
            "requested_work_mode": "OFFICE",
            "reason": "Biometric scanner offline",
        },
    )
    assert corr_res.status_code == 201
    corr_id = corr_res.data["id"]

    # Peer cannot approve; Manager can approve
    assert auth_client(role_users["peer"].user).post(f"/api/v1/attendance/corrections/{corr_id}/approve/").status_code in (403, 404)
    app_res = auth_client(mgr.user).post(f"/api/v1/attendance/corrections/{corr_id}/approve/", {"review_notes": "Verified"})
    assert app_res.status_code == 200
    assert app_res.data["status"] == "APPROVED"


@pytest.mark.django_db
def test_leave_holiday_exclusion_overlap_balance_and_hr_override(role_users):
    emp = role_users["employee"]
    mgr = role_users["manager"]
    hr = role_users["hr"]

    cl = LeaveType.objects.create(name="Casual Leave", code="CL", is_paid=True)
    LeavePolicy.objects.create(leave_type=cl, name="CL Policy", annual_quota=Decimal("12.00"), accrual_frequency="ANNUAL")
    LeaveBalance.objects.create(employee=emp, leave_type=cl, year=2026, allocated=Decimal("5.00"))

    # Wednesday 2026-07-01 to Friday 2026-07-03 (3 weekdays), with 2026-07-02 as Holiday -> 2 working leave days!
    Holiday.objects.create(name="Mid-week Holiday", date=date(2026, 7, 2), holiday_type="PUBLIC")

    client = auth_client(emp.user)
    res = client.post(
        "/api/v1/leave/requests/",
        {"leave_type": cl.id, "start_date": "2026-07-01", "end_date": "2026-07-03", "reason": "Personal work"},
    )
    assert res.status_code == 201
    assert Decimal(str(res.data["total_days"])) == Decimal("2.00")
    leave_id = res.data["id"]

    # Balance should have 2.00 pending, 3.00 available
    bal = LeaveBalance.objects.get(employee=emp, leave_type=cl, year=2026)
    assert bal.pending == Decimal("2.00")
    assert bal.available == Decimal("3.00")

    # Duplicate / overlapping request rejected
    dup = client.post(
        "/api/v1/leave/requests/",
        {"leave_type": cl.id, "start_date": "2026-07-01", "end_date": "2026-07-01", "reason": "Overlap"},
    )
    assert dup.status_code == 400

    # Exceeding available balance rejected (requesting 4 days when 3 available)
    over = client.post(
        "/api/v1/leave/requests/",
        {"leave_type": cl.id, "start_date": "2026-07-13", "end_date": "2026-07-16", "reason": "Too long"},
    )
    assert over.status_code == 400

    # Manager approves
    app = auth_client(mgr.user).post(f"/api/v1/leave/requests/{leave_id}/approve/", {"review_notes": "Approved"})
    assert app.status_code == 200
    bal.refresh_from_db()
    assert bal.pending == Decimal("0.00")
    assert bal.used == Decimal("2.00")

    # HR override to CANCELLED restores balance and logs audit
    ovr = auth_client(hr.user).post(
        f"/api/v1/leave/requests/{leave_id}/hr-override/",
        {"status": "CANCELLED", "override_reason": "Employee returned early"},
    )
    assert ovr.status_code == 200
    assert ovr.data["is_hr_override"] is True
    bal.refresh_from_db()
    assert bal.used == Decimal("0.00")
    assert bal.available == Decimal("5.00")
