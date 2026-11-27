from decimal import Decimal
from django.conf import settings
from django.db import models


class Resignation(models.Model):
    STATUS_CHOICES = [
        ("SUBMITTED", "Submitted"),
        ("MANAGER_APPROVED", "Manager Approved"),
        ("HR_APPROVED", "HR Approved / Serving Notice"),
        ("COMPLETED", "Exit Completed"),
        ("REJECTED", "Rejected"),
        ("WITHDRAWN", "Withdrawn"),
    ]

    employee = models.OneToOneField(
        "employees.Employee", on_delete=models.CASCADE, related_name="resignation"
    )
    resignation_date = models.DateField()
    proposed_last_working_day = models.DateField()
    approved_last_working_day = models.DateField(null=True, blank=True)
    reason = models.TextField()
    status = models.CharField(max_length=25, choices=STATUS_CHOICES, default="SUBMITTED", db_index=True)
    manager_approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="manager_approved_resignations",
    )
    manager_approved_at = models.DateTimeField(null=True, blank=True)
    hr_approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="hr_approved_resignations",
    )
    hr_approved_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class ExitChecklistItem(models.Model):
    resignation = models.ForeignKey(
        Resignation, on_delete=models.CASCADE, related_name="checklist_items"
    )
    title = models.CharField(max_length=200)
    department_owner = models.CharField(max_length=60, default="HR")
    is_completed = models.BooleanField(default=False)
    completed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    completed_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["id"]


class ExitInterview(models.Model):
    resignation = models.OneToOneField(
        Resignation, on_delete=models.CASCADE, related_name="exit_interview"
    )
    conducted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    interview_date = models.DateField()
    primary_exit_reason = models.CharField(max_length=150)
    overall_experience_rating = models.PositiveSmallIntegerField(default=4)
    would_recommend = models.BooleanField(default=True)
    feedback = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)


class FullAndFinalSettlement(models.Model):
    STATUS_CHOICES = [
        ("DRAFT", "Draft"),
        ("APPROVED", "Approved"),
        ("PAID", "Paid"),
    ]

    resignation = models.OneToOneField(
        Resignation, on_delete=models.CASCADE, related_name="fnf_settlement"
    )
    pending_salary = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    leave_encashment = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    gratuity_payout = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    notice_pay_recovery = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    other_deductions = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    net_settlement = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="DRAFT")
    settlement_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True, default="")
    prepared_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        self.net_settlement = (
            self.pending_salary + self.leave_encashment + self.gratuity_payout
            - self.notice_pay_recovery - self.other_deductions
        )
        super().save(*args, **kwargs)
