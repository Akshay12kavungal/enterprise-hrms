from decimal import Decimal
from django.conf import settings
from django.db import models


class CompanySettings(models.Model):
    company_name = models.CharField(max_length=200, default="Acme Tech Solutions Pvt. Ltd.")
    legal_name = models.CharField(max_length=255, blank=True, default="")
    company_code = models.CharField(max_length=20, default="ACME")
    employee_id_prefix = models.CharField(max_length=16, default="EMP")
    employee_id_padding = models.PositiveSmallIntegerField(default=4)
    website = models.URLField(blank=True, default="")
    email = models.EmailField(blank=True, default="hr@acmetech.local")
    phone = models.CharField(max_length=30, blank=True, default="")
    address = models.TextField(blank=True, default="")
    pan_number = models.CharField(max_length=20, blank=True, default="")
    tan_number = models.CharField(max_length=20, blank=True, default="")
    gstin = models.CharField(max_length=20, blank=True, default="")
    pf_establishment_id = models.CharField(max_length=50, blank=True, default="")
    esi_code = models.CharField(max_length=50, blank=True, default="")
    fiscal_year_start_month = models.PositiveSmallIntegerField(default=4)
    working_days = models.JSONField(default=list, help_text="Weekday numbers 0=Mon .. 6=Sun")
    weekly_off_days = models.JSONField(default=list, help_text="Weekday numbers 0=Mon .. 6=Sun")
    default_notice_period_days = models.PositiveSmallIntegerField(default=60)
    logo_url = models.CharField(max_length=500, blank=True, default="")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "Company Settings"

    def save(self, *args, **kwargs):
        if not self.working_days:
            self.working_days = [0, 1, 2, 3, 4]
        if not self.weekly_off_days:
            self.weekly_off_days = [5, 6]
        super().save(*args, **kwargs)

    @classmethod
    def get_solo(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class Department(models.Model):
    name = models.CharField(max_length=120)
    code = models.CharField(max_length=30, unique=True)
    description = models.TextField(blank=True, default="")
    parent = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="sub_departments"
    )
    head = models.ForeignKey(
        "employees.Employee",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="headed_departments",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.code})"


class Designation(models.Model):
    title = models.CharField(max_length=120)
    code = models.CharField(max_length=30, unique=True)
    level = models.PositiveSmallIntegerField(default=1)
    grade = models.CharField(max_length=20, blank=True, default="")
    department = models.ForeignKey(
        Department, on_delete=models.SET_NULL, null=True, blank=True, related_name="designations"
    )
    description = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["level", "title"]

    def __str__(self):
        return f"{self.title} (L{self.level})"


class WorkLocation(models.Model):
    name = models.CharField(max_length=120)
    code = models.CharField(max_length=30, unique=True)
    address = models.TextField(blank=True, default="")
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100, blank=True, default="")
    country = models.CharField(max_length=100, default="India")
    postal_code = models.CharField(max_length=20, blank=True, default="")
    timezone = models.CharField(max_length=64, default="Asia/Kolkata")
    is_head_office = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} - {self.city}"


class Shift(models.Model):
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=30, unique=True)
    start_time = models.TimeField()
    end_time = models.TimeField()
    grace_period_minutes = models.PositiveSmallIntegerField(default=15)
    half_day_hours = models.DecimalField(max_digits=4, decimal_places=2, default=Decimal("4.00"))
    full_day_hours = models.DecimalField(max_digits=4, decimal_places=2, default=Decimal("8.00"))
    break_minutes = models.PositiveSmallIntegerField(default=60)
    is_night_shift = models.BooleanField(default=False)
    is_default = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["start_time", "name"]

    def __str__(self):
        return f"{self.name} ({self.start_time:%H:%M}-{self.end_time:%H:%M})"


class Holiday(models.Model):
    PUBLIC = "PUBLIC"
    OPTIONAL = "OPTIONAL"
    COMPANY = "COMPANY"
    TYPE_CHOICES = [
        (PUBLIC, "Public Holiday"),
        (OPTIONAL, "Optional / Restricted Holiday"),
        (COMPANY, "Company Holiday"),
    ]

    name = models.CharField(max_length=150)
    date = models.DateField(db_index=True)
    holiday_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default=PUBLIC)
    location = models.ForeignKey(
        WorkLocation, on_delete=models.SET_NULL, null=True, blank=True, related_name="holidays"
    )
    description = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["date", "name"]
        constraints = [
            models.UniqueConstraint(fields=["date", "name", "location"], name="uniq_holiday_date_name_loc")
        ]

    def __str__(self):
        return f"{self.name} ({self.date})"


class Announcement(models.Model):
    CATEGORY_CHOICES = [
        ("GENERAL", "General"),
        ("POLICY", "Policy Update"),
        ("EVENT", "Event"),
        ("URGENT", "Urgent"),
    ]

    title = models.CharField(max_length=200)
    content = models.TextField()
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default="GENERAL")
    is_pinned = models.BooleanField(default=False)
    published_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="announcements"
    )

    class Meta:
        ordering = ["-is_pinned", "-published_at"]

    def __str__(self):
        return self.title
