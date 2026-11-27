from decimal import Decimal
from django.db import models


class PerformanceCycle(models.Model):
    STATUS_CHOICES = [
        ("DRAFT", "Draft"),
        ("ACTIVE", "Active"),
        ("CLOSED", "Closed"),
    ]

    name = models.CharField(max_length=150)
    start_date = models.DateField()
    end_date = models.DateField()
    self_review_deadline = models.DateField(null=True, blank=True)
    manager_review_deadline = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="ACTIVE")
    description = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-start_date"]

    def __str__(self):
        return self.name


class Goal(models.Model):
    STATUS_CHOICES = [
        ("NOT_STARTED", "Not Started"),
        ("IN_PROGRESS", "In Progress"),
        ("COMPLETED", "Completed"),
        ("DEFERRED", "Deferred"),
    ]

    employee = models.ForeignKey(
        "employees.Employee", on_delete=models.CASCADE, related_name="goals"
    )
    cycle = models.ForeignKey(
        PerformanceCycle, on_delete=models.SET_NULL, null=True, blank=True, related_name="goals"
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True, default="")
    kpi_metric = models.CharField(max_length=150, blank=True, default="")
    weightage = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("25.00"))
    progress_percent = models.PositiveSmallIntegerField(default=0)
    target_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="IN_PROGRESS")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]


class PerformanceReview(models.Model):
    STATUS_CHOICES = [
        ("SELF_PENDING", "Self Assessment Pending"),
        ("MANAGER_PENDING", "Manager Review Pending"),
        ("COMPLETED", "Completed"),
    ]

    cycle = models.ForeignKey(
        PerformanceCycle, on_delete=models.CASCADE, related_name="reviews"
    )
    employee = models.ForeignKey(
        "employees.Employee", on_delete=models.CASCADE, related_name="performance_reviews"
    )
    reviewer = models.ForeignKey(
        "employees.Employee",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="conducted_reviews",
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="SELF_PENDING", db_index=True)
    self_assessment = models.TextField(blank=True, default="")
    self_rating = models.DecimalField(max_digits=3, decimal_places=1, null=True, blank=True)
    self_submitted_at = models.DateTimeField(null=True, blank=True)

    manager_feedback = models.TextField(blank=True, default="")
    manager_rating = models.DecimalField(max_digits=3, decimal_places=1, null=True, blank=True)
    final_rating = models.DecimalField(max_digits=3, decimal_places=1, null=True, blank=True)
    promotion_recommended = models.BooleanField(default=False)
    salary_revision_recommended_percent = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal("0.00")
    )
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["cycle", "employee"], name="uniq_review_cycle_employee")
        ]


class PerformanceImprovementPlan(models.Model):
    STATUS_CHOICES = [
        ("ACTIVE", "Active"),
        ("SUCCESSFUL", "Completed Successfully"),
        ("EXTENDED", "Extended"),
        ("TERMINATED", "Unsuccessful / Terminated"),
    ]

    employee = models.ForeignKey(
        "employees.Employee", on_delete=models.CASCADE, related_name="pips"
    )
    manager = models.ForeignKey(
        "employees.Employee", on_delete=models.SET_NULL, null=True, related_name="managed_pips"
    )
    start_date = models.DateField()
    end_date = models.DateField()
    reason = models.TextField()
    milestones = models.TextField(blank=True, default="")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="ACTIVE")
    outcome_notes = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
