from decimal import Decimal
from django.conf import settings
from django.db import models


class JobOpening(models.Model):
    STATUS_CHOICES = [
        ("OPEN", "Open"),
        ("ON_HOLD", "On Hold"),
        ("CLOSED", "Closed"),
        ("FILLED", "Filled"),
    ]
    EMPLOYMENT_TYPES = [
        ("FULL_TIME", "Full Time"),
        ("PART_TIME", "Part Time"),
        ("CONTRACT", "Contract"),
        ("INTERN", "Intern"),
    ]

    title = models.CharField(max_length=150)
    code = models.CharField(max_length=30, unique=True)
    department = models.ForeignKey(
        "organization.Department", on_delete=models.SET_NULL, null=True, related_name="job_openings"
    )
    designation = models.ForeignKey(
        "organization.Designation", on_delete=models.SET_NULL, null=True, blank=True
    )
    work_location = models.ForeignKey(
        "organization.WorkLocation", on_delete=models.SET_NULL, null=True, blank=True
    )
    hiring_manager = models.ForeignKey(
        "employees.Employee", on_delete=models.SET_NULL, null=True, blank=True, related_name="managed_jobs"
    )
    employment_type = models.CharField(max_length=20, choices=EMPLOYMENT_TYPES, default="FULL_TIME")
    positions_count = models.PositiveSmallIntegerField(default=1)
    experience_min_years = models.PositiveSmallIntegerField(default=0)
    experience_max_years = models.PositiveSmallIntegerField(default=5)
    budget_min_ctc = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    budget_max_ctc = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    skills_required = models.JSONField(default=list, blank=True)
    description = models.TextField(blank=True, default="")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="OPEN", db_index=True)
    target_closing_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.code} - {self.title}"


class Candidate(models.Model):
    STAGE_CHOICES = [
        ("APPLIED", "Applied"),
        ("SCREENING", "Screening"),
        ("INTERVIEW", "Interview"),
        ("OFFERED", "Offered"),
        ("HIRED", "Hired"),
        ("REJECTED", "Rejected"),
        ("WITHDRAWN", "Withdrawn"),
    ]

    job_opening = models.ForeignKey(
        JobOpening, on_delete=models.CASCADE, related_name="candidates"
    )
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    email = models.EmailField(db_index=True)
    phone = models.CharField(max_length=30, blank=True, default="")
    current_company = models.CharField(max_length=150, blank=True, default="")
    experience_years = models.DecimalField(max_digits=4, decimal_places=1, default=Decimal("0.0"))
    current_ctc = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    expected_ctc = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    notice_period_days = models.PositiveSmallIntegerField(default=30)
    source = models.CharField(max_length=50, default="Career Portal")
    resume_file = models.FileField(upload_to="resumes/%Y/%m/", null=True, blank=True)
    resume_url = models.CharField(max_length=500, blank=True, default="")
    stage = models.CharField(max_length=20, choices=STAGE_CHOICES, default="APPLIED", db_index=True)
    notes = models.TextField(blank=True, default="")
    converted_employee = models.OneToOneField(
        "employees.Employee",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="source_candidate",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["job_opening", "email"], name="uniq_candidate_job_email")
        ]

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip()


class Interview(models.Model):
    STATUS_CHOICES = [
        ("SCHEDULED", "Scheduled"),
        ("COMPLETED", "Completed"),
        ("CANCELLED", "Cancelled"),
        ("NO_SHOW", "No Show"),
    ]
    RECOMMENDATION_CHOICES = [
        ("PENDING", "Pending"),
        ("STRONG_HIRE", "Strong Hire"),
        ("HIRE", "Hire"),
        ("HOLD", "Hold"),
        ("NO_HIRE", "No Hire"),
    ]

    candidate = models.ForeignKey(
        Candidate, on_delete=models.CASCADE, related_name="interviews"
    )
    round_name = models.CharField(max_length=100)
    interviewer = models.ForeignKey(
        "employees.Employee", on_delete=models.SET_NULL, null=True, related_name="interviews"
    )
    scheduled_at = models.DateTimeField()
    duration_minutes = models.PositiveSmallIntegerField(default=45)
    meeting_link = models.CharField(max_length=500, blank=True, default="")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="SCHEDULED")
    rating = models.PositiveSmallIntegerField(null=True, blank=True)
    recommendation = models.CharField(
        max_length=20, choices=RECOMMENDATION_CHOICES, default="PENDING"
    )
    feedback = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-scheduled_at"]


class OfferLetter(models.Model):
    STATUS_CHOICES = [
        ("DRAFT", "Draft"),
        ("SENT", "Sent"),
        ("ACCEPTED", "Accepted"),
        ("DECLINED", "Declined"),
    ]

    candidate = models.OneToOneField(
        Candidate, on_delete=models.CASCADE, related_name="offer_letter"
    )
    offered_ctc = models.DecimalField(max_digits=12, decimal_places=2)
    joining_date = models.DateField()
    designation = models.ForeignKey(
        "organization.Designation", on_delete=models.SET_NULL, null=True, blank=True
    )
    work_location = models.ForeignKey(
        "organization.WorkLocation", on_delete=models.SET_NULL, null=True, blank=True
    )
    offer_terms = models.TextField(blank=True, default="")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="DRAFT")
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    issued_at = models.DateTimeField(auto_now_add=True)
