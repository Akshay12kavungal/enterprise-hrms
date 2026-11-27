from django.conf import settings
from django.db import models


class Employee(models.Model):
    EMPLOYMENT_TYPES = [
        ("FULL_TIME", "Full Time"),
        ("PART_TIME", "Part Time"),
        ("CONTRACT", "Contract"),
        ("INTERN", "Intern"),
    ]
    STATUS_CHOICES = [
        ("ACTIVE", "Active"),
        ("PROBATION", "Probation"),
        ("NOTICE_PERIOD", "Notice Period"),
        ("ON_LEAVE", "On Leave"),
        ("RESIGNED", "Resigned"),
        ("TERMINATED", "Terminated"),
    ]
    GENDER_CHOICES = [
        ("MALE", "Male"),
        ("FEMALE", "Female"),
        ("NON_BINARY", "Non-Binary"),
        ("PREFER_NOT_TO_SAY", "Prefer Not To Say"),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="employee_profile",
    )
    employee_id = models.CharField(max_length=32, unique=True, db_index=True)
    first_name = models.CharField(max_length=100)
    middle_name = models.CharField(max_length=100, blank=True, default="")
    last_name = models.CharField(max_length=100)
    work_email = models.EmailField(unique=True, db_index=True)
    personal_email = models.EmailField(blank=True, default="")
    phone = models.CharField(max_length=30, blank=True, default="")
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=25, choices=GENDER_CHOICES, blank=True, default="")
    marital_status = models.CharField(max_length=20, blank=True, default="")
    blood_group = models.CharField(max_length=10, blank=True, default="")
    current_address = models.TextField(blank=True, default="")
    permanent_address = models.TextField(blank=True, default="")
    avatar_url = models.CharField(max_length=500, blank=True, default="")
    bio = models.TextField(blank=True, default="")
    skills = models.JSONField(default=list, blank=True)

    department = models.ForeignKey(
        "organization.Department",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="employees",
    )
    designation = models.ForeignKey(
        "organization.Designation",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="employees",
    )
    reporting_manager = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="direct_reports",
    )
    work_location = models.ForeignKey(
        "organization.WorkLocation",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="employees",
    )
    shift = models.ForeignKey(
        "organization.Shift",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="employees",
    )

    employment_type = models.CharField(max_length=20, choices=EMPLOYMENT_TYPES, default="FULL_TIME")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="ACTIVE", db_index=True)
    joining_date = models.DateField(db_index=True)
    confirmation_date = models.DateField(null=True, blank=True)
    probation_end_date = models.DateField(null=True, blank=True)
    exit_date = models.DateField(null=True, blank=True)
    notice_period_days = models.PositiveSmallIntegerField(default=60)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["employee_id"]
        indexes = [
            models.Index(fields=["department", "status"]),
            models.Index(fields=["reporting_manager", "status"]),
        ]

    def __str__(self):
        return f"{self.employee_id} - {self.full_name}"

    @property
    def full_name(self):
        parts = [self.first_name, self.middle_name, self.last_name]
        return " ".join(p for p in parts if p).strip()


class EmployeeSensitiveProfile(models.Model):
    """Restricted KYC, Tax, and Bank details. Never exposed in directory/manager serializers."""

    employee = models.OneToOneField(
        Employee, on_delete=models.CASCADE, related_name="sensitive_profile"
    )
    bank_name = models.CharField(max_length=120, blank=True, default="")
    bank_branch = models.CharField(max_length=120, blank=True, default="")
    bank_account_number = models.CharField(max_length=50, blank=True, default="")
    ifsc_code = models.CharField(max_length=20, blank=True, default="")
    pan_number = models.CharField(max_length=20, blank=True, default="")
    aadhaar_number = models.CharField(max_length=20, blank=True, default="")
    uan_number = models.CharField(max_length=30, blank=True, default="")
    pf_number = models.CharField(max_length=40, blank=True, default="")
    esi_number = models.CharField(max_length=40, blank=True, default="")
    passport_number = models.CharField(max_length=30, blank=True, default="")
    tax_regime = models.CharField(
        max_length=10,
        choices=[("NEW", "New Regime"), ("OLD", "Old Regime")],
        default="NEW",
    )
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"SensitiveProfile({self.employee.employee_id})"


class EmergencyContact(models.Model):
    employee = models.ForeignKey(
        Employee, on_delete=models.CASCADE, related_name="emergency_contacts"
    )
    name = models.CharField(max_length=120)
    relationship = models.CharField(max_length=60)
    phone = models.CharField(max_length=30)
    alternate_phone = models.CharField(max_length=30, blank=True, default="")
    address = models.TextField(blank=True, default="")
    is_primary = models.BooleanField(default=False)

    class Meta:
        ordering = ["-is_primary", "name"]


class EmployeeDocument(models.Model):
    DOC_TYPES = [
        ("CONTRACT", "Employment Contract"),
        ("OFFER_LETTER", "Offer Letter"),
        ("ID_PROOF", "Government ID Proof"),
        ("PAN_CARD", "PAN Card"),
        ("EDUCATION", "Education Certificate"),
        ("EXPERIENCE", "Previous Experience Letter"),
        ("OTHER", "Other"),
    ]

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="documents")
    title = models.CharField(max_length=200)
    document_type = models.CharField(max_length=30, choices=DOC_TYPES, default="OTHER")
    file = models.FileField(upload_to="employee_documents/%Y/%m/", null=True, blank=True)
    file_url = models.CharField(max_length=500, blank=True, default="")
    is_verified = models.BooleanField(default=False)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="verified_employee_documents",
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="uploaded_employee_documents",
    )
    expiry_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class EmploymentHistory(models.Model):
    EVENT_TYPES = [
        ("JOINED", "Joined"),
        ("PROMOTION", "Promotion"),
        ("TRANSFER", "Transfer"),
        ("DESIGNATION_CHANGE", "Designation Change"),
        ("STATUS_CHANGE", "Status Change"),
        ("RESIGNATION", "Resignation"),
        ("EXIT", "Exit"),
    ]

    employee = models.ForeignKey(
        Employee, on_delete=models.CASCADE, related_name="employment_history"
    )
    event_type = models.CharField(max_length=30, choices=EVENT_TYPES)
    effective_date = models.DateField()
    previous_department = models.CharField(max_length=120, blank=True, default="")
    new_department = models.CharField(max_length=120, blank=True, default="")
    previous_designation = models.CharField(max_length=120, blank=True, default="")
    new_designation = models.CharField(max_length=120, blank=True, default="")
    previous_location = models.CharField(max_length=120, blank=True, default="")
    new_location = models.CharField(max_length=120, blank=True, default="")
    notes = models.TextField(blank=True, default="")
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-effective_date", "-created_at"]


class HRRequest(models.Model):
    CATEGORY_CHOICES = [
        ("PAYROLL", "Payroll & Tax"),
        ("DOCUMENTS", "Letters & Documents"),
        ("IT_ACCESS", "IT & Access"),
        ("POLICY", "Policy Clarification"),
        ("GRIEVANCE", "Grievance"),
        ("OTHER", "Other"),
    ]
    PRIORITY_CHOICES = [
        ("LOW", "Low"),
        ("MEDIUM", "Medium"),
        ("HIGH", "High"),
        ("URGENT", "Urgent"),
    ]
    STATUS_CHOICES = [
        ("OPEN", "Open"),
        ("IN_PROGRESS", "In Progress"),
        ("RESOLVED", "Resolved"),
        ("CLOSED", "Closed"),
    ]

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="hr_requests")
    title = models.CharField(max_length=200)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default="OTHER")
    priority = models.CharField(max_length=15, choices=PRIORITY_CHOICES, default="MEDIUM")
    description = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="OPEN", db_index=True)
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_hr_requests",
    )
    resolution_notes = models.TextField(blank=True, default="")
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
