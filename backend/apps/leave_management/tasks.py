from celery import shared_task
from .services import run_leave_accrual


@shared_task
def run_monthly_leave_accrual():
    count = run_leave_accrual()
    return f"Updated {count} leave balance records."
