from celery import shared_task
from django.utils import timezone
from apps.employees.models import Employee
from apps.organization.models import CompanySettings, Holiday
from .models import AttendanceRecord


@shared_task
def mark_daily_absences():
    today = timezone.localdate()
    settings_obj = CompanySettings.get_solo()
    if today.weekday() in (settings_obj.weekly_off_days or [5, 6]):
        return "Skipped weekly off"
    if Holiday.objects.filter(date=today, is_active=True, location__isnull=True).exists():
        return "Skipped public holiday"

    active_employees = Employee.objects.filter(status__in=["ACTIVE", "PROBATION", "NOTICE_PERIOD"])
    created_count = 0
    for emp in active_employees:
        if not AttendanceRecord.objects.filter(employee=emp, date=today).exists():
            AttendanceRecord.objects.create(
                employee=emp,
                date=today,
                status="ABSENT",
                notes="Auto-marked absent by daily attendance job",
            )
            created_count += 1
    return f"Marked {created_count} absent records for {today}"
