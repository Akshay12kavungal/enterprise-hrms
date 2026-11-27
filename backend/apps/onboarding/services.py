from datetime import date, timedelta
from django.db import transaction
from django.utils import timezone
from .models import OnboardingChecklist, OnboardingTask

DEFAULT_ONBOARDING_TASKS = [
    ("Submit Government ID, PAN, and Education Documents", "DOCUMENTS", "EMPLOYEE"),
    ("HR Document Verification & Background Check", "DOCUMENTS", "HR_ADMIN"),
    ("Provide Bank Account & Tax Regime Details", "FINANCE", "EMPLOYEE"),
    ("Provision Company Email, Slack & Git Access", "IT_SETUP", "SUPER_ADMIN"),
    ("Assign Laptop & Peripherals", "IT_SETUP", "HR_ADMIN"),
    ("Complete Security & Code of Conduct Orientation", "ORIENTATION", "EMPLOYEE"),
]


@transaction.atomic
def create_default_onboarding_checklist(employee, actor=None) -> OnboardingChecklist:
    j_date = (
        date.fromisoformat(employee.joining_date)
        if isinstance(employee.joining_date, str)
        else employee.joining_date
    )
    checklist, created = OnboardingChecklist.objects.get_or_create(
        employee=employee,
        defaults={
            "target_completion_date": j_date + timedelta(days=14),
            "created_by": actor if (actor and actor.is_authenticated) else None,
        },
    )
    if created:
        for title, category, role in DEFAULT_ONBOARDING_TASKS:
            OnboardingTask.objects.create(
                checklist=checklist,
                title=title,
                category=category,
                assigned_role=role,
                due_date=j_date + timedelta(days=7),
            )
    return checklist


@transaction.atomic
def toggle_onboarding_task(task: OnboardingTask, user) -> OnboardingTask:
    task.is_completed = not task.is_completed
    task.completed_by = user if task.is_completed else None
    task.completed_at = timezone.now() if task.is_completed else None
    task.save()

    checklist = task.checklist
    all_done = not checklist.tasks.filter(is_completed=False).exists()
    checklist.status = "COMPLETED" if all_done else "IN_PROGRESS"
    checklist.completed_at = timezone.now() if all_done else None
    checklist.save(update_fields=["status", "completed_at"])
    return task
