from datetime import date
import pytest
from apps.assets.models import Asset
from apps.performance.models import PerformanceCycle, PerformanceReview
from apps.recruitment.models import Candidate, JobOpening
from .conftest import auth_client


@pytest.mark.django_db
def test_recruitment_conversion_and_onboarding(role_users, seed_base):
    hr_client = auth_client(role_users["hr"].user)
    job = JobOpening.objects.create(
        title="QA Engineer", code="JOB-QA", department=seed_base["dept"], designation=seed_base["desig"], work_location=seed_base["loc"]
    )
    cand = Candidate.objects.create(
        job_opening=job, first_name="Asha", last_name="Patel", email="asha@example.com", stage="OFFERED"
    )
    conv = hr_client.post(f"/api/v1/recruitment/candidates/{cand.id}/convert/", {"joining_date": "2026-06-01"})
    assert conv.status_code == 201
    checklist_id = conv.data["checklist_id"]

    # Toggle an onboarding task
    cl = hr_client.get(f"/api/v1/onboarding/checklists/{checklist_id}/")
    assert cl.status_code == 200
    first_task_id = cl.data["tasks"][0]["id"]
    tog = hr_client.post(f"/api/v1/onboarding/tasks/{first_task_id}/toggle/")
    assert tog.status_code == 200
    assert tog.data["is_completed"] is True


@pytest.mark.django_db
def test_performance_asset_exit_and_reports(role_users, seed_base):
    emp = role_users["employee"]
    mgr = role_users["manager"]
    hr = role_users["hr"]

    # Performance review self + manager
    cycle = PerformanceCycle.objects.create(name="FY26", start_date=date(2026, 4, 1), end_date=date(2027, 3, 31))
    rev = PerformanceReview.objects.create(cycle=cycle, employee=emp, reviewer=mgr)
    assert auth_client(emp.user).post(f"/api/v1/performance/reviews/{rev.id}/submit-self/", {"self_assessment": "Delivered API", "self_rating": "4.5"}).status_code == 200
    mgr_sub = auth_client(mgr.user).post(f"/api/v1/performance/reviews/{rev.id}/submit-manager/", {"manager_feedback": "Great work", "manager_rating": "4.5", "promotion_recommended": True})
    assert mgr_sub.status_code == 200
    assert mgr_sub.data["status"] == "COMPLETED"

    # Asset assignment prevents exit completion until returned
    asset = Asset.objects.create(asset_tag="AST-01", name="ThinkPad", serial_number="SN-001")
    assign_res = auth_client(hr.user).post(
        "/api/v1/assets/assignments/",
        {"asset": asset.id, "employee": emp.id, "assigned_date": "2026-01-01"},
    )
    assert assign_res.status_code == 201
    assign_id = assign_res.data["id"]

    # Resignation submission -> manager approve -> hr approve -> blocked exit -> return asset -> complete exit
    resig = auth_client(emp.user).post(
        "/api/v1/offboarding/resignations/",
        {"resignation_date": "2026-05-01", "proposed_last_working_day": "2026-06-30", "reason": "Higher studies"},
    )
    assert resig.status_code == 201
    resig_id = resig.data["id"]

    assert auth_client(mgr.user).post(f"/api/v1/offboarding/resignations/{resig_id}/manager-approve/").status_code == 200
    assert auth_client(hr.user).post(f"/api/v1/offboarding/resignations/{resig_id}/hr-approve/").status_code == 200

    # Blocked because asset still assigned
    assert auth_client(hr.user).post(f"/api/v1/offboarding/resignations/{resig_id}/complete/").status_code == 400

    # Return asset then complete exit
    assert auth_client(hr.user).post(f"/api/v1/assets/assignments/{assign_id}/return-asset/", {"condition_on_return": "GOOD"}).status_code == 200
    comp = auth_client(hr.user).post(f"/api/v1/offboarding/resignations/{resig_id}/complete/")
    assert comp.status_code == 200
    emp.user.refresh_from_db()
    assert emp.user.is_active is False

    # Dashboards & CSV/XLSX exports
    dash = auth_client(hr.user).get("/api/v1/reports/dashboard/")
    assert dash.status_code == 200
    assert "hr_dashboard" in dash.data

    csv_exp = auth_client(hr.user).get("/api/v1/reports/export/employees/?format=csv")
    assert csv_exp.status_code == 200
    xlsx_exp = auth_client(hr.user).get("/api/v1/reports/export/employees/?format=xlsx")
    assert xlsx_exp.status_code == 200
