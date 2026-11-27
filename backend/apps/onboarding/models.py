from django.conf import settings
from django.db import models


class OnboardingChecklist(models.Model):
    STATUS_CHOICES = [
        ("NOT_STARTED", "Not Started"),
        ("IN_PROGRESS", "In Progress"),
        ("COMPLETED", "Completed"),
    ]

    employee = models.OneToOneField(
        "employees.Employee", on_delete=models.CASCADE, related_name="onboarding_checklist"
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="IN_PROGRESS")
    buddy = models.ForeignKey(
        "employees.Employee",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="mentored_onboardings",
    )
    target_completion_date = models.DateField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class OnboardingTask(models.Model):
    CATEGORY_CHOICES = [
        ("DOCUMENTS", "Document Verification"),
        ("IT_SETUP", "IT & Equipment Setup"),
        ("FINANCE", "Payroll & Bank Setup"),
        ("ORIENTATION", "Orientation & Policy"),
    ]

    checklist = models.ForeignKey(
        OnboardingChecklist, on_delete=models.CASCADE, related_name="tasks"
    )
    title = models.CharField(max_length=200)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default="ORIENTATION")
    assigned_role = models.CharField(max_length=30, default="HR_ADMIN")
    due_date = models.DateField(null=True, blank=True)
    is_completed = models.BooleanField(default=False)
    completed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    completed_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["id"]
