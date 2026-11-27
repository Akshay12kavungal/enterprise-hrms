from decimal import Decimal
from django.conf import settings
from django.db import models


class LeaveType(models.Model):
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=20, unique=True)
    description = models.TextField(blank=True, default="")
    is_paid = models.BooleanField(default=True)
    requires_approval = models.BooleanField(default=True)
    allow_half_day = models.BooleanField(default=True)
    allow_negative_balance = models.BooleanField(default=False)
    max_consecutive_days = models.PositiveSmallIntegerField(null=True, blank=True)
    color = models.CharField(max_length=20, default="#4f46e5")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.code})"


class LeavePolicy(models.Model):
    ACCRUAL_CHOICES = [
        ("ANNUAL", "Annual Upfront"),
        ("MONTHLY", "Monthly Accrual"),
        ("QUARTERLY", "Quarterly Accrual"),
    ]

    leave_type = models.ForeignKey(
        LeaveType, on_delete=models.CASCADE, related_name="policies"
    )
    name = models.CharField(max_length=120)
    annual_quota = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("12.00"))
    accrual_frequency = models.CharField(max_length=20, choices=ACCRUAL_CHOICES, default="MONTHLY")
    accrual_amount = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("1.00"))
    max_carry_forward = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    applicable_after_days = models.PositiveSmallIntegerField(default=0)
    applicable_employment_types = models.JSONField(default=list, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["leave_type__name", "name"]

    def __str__(self):
        return f"{self.name} ({self.leave_type.code})"


class LeaveBalance(models.Model):
    employee = models.ForeignKey(
        "employees.Employee", on_delete=models.CASCADE, related_name="leave_balances"
    )
    leave_type = models.ForeignKey(
        LeaveType, on_delete=models.CASCADE, related_name="balances"
    )
    year = models.PositiveIntegerField(db_index=True)
    allocated = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("0.00"))
    carried_forward = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("0.00"))
    used = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("0.00"))
    pending = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("0.00"))
    lapsed = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("0.00"))
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-year", "leave_type__name"]
        constraints = [
            models.UniqueConstraint(
                fields=["employee", "leave_type", "year"], name="uniq_leave_balance_emp_type_year"
            )
        ]

    @property
    def available(self) -> Decimal:
        return self.allocated + self.carried_forward - self.used - self.pending - self.lapsed

    def __str__(self):
        return f"{self.employee.employee_id} - {self.leave_type.code} ({self.year}): {self.available}"


class LeaveRequest(models.Model):
    STATUS_CHOICES = [
        ("PENDING", "Pending"),
        ("APPROVED", "Approved"),
        ("REJECTED", "Rejected"),
        ("CANCELLED", "Cancelled"),
    ]
    HALF_DAY_SESSIONS = [
        ("FIRST_HALF", "First Half"),
        ("SECOND_HALF", "Second Half"),
    ]

    employee = models.ForeignKey(
        "employees.Employee", on_delete=models.CASCADE, related_name="leave_requests"
    )
    leave_type = models.ForeignKey(
        LeaveType, on_delete=models.PROTECT, related_name="requests"
    )
    start_date = models.DateField(db_index=True)
    end_date = models.DateField(db_index=True)
    is_half_day = models.BooleanField(default=False)
    half_day_session = models.CharField(
        max_length=20, choices=HALF_DAY_SESSIONS, blank=True, default=""
    )
    total_days = models.DecimalField(max_digits=5, decimal_places=2)
    reason = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="PENDING", db_index=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_leave_requests",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_notes = models.TextField(blank=True, default="")
    is_hr_override = models.BooleanField(default=False)
    override_reason = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["employee", "start_date", "end_date"]),
        ]


class LeaveAuditLog(models.Model):
    leave_request = models.ForeignKey(
        LeaveRequest, on_delete=models.CASCADE, related_name="audit_trail"
    )
    action = models.CharField(max_length=30)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    previous_status = models.CharField(max_length=20, blank=True, default="")
    new_status = models.CharField(max_length=20)
    notes = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
