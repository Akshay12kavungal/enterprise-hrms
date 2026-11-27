from decimal import Decimal
from django.conf import settings
from django.db import models


class Asset(models.Model):
    CATEGORIES = [
        ("LAPTOP", "Laptop"),
        ("MONITOR", "Monitor"),
        ("PHONE", "Mobile Phone"),
        ("ACCESSORY", "Accessory / Peripheral"),
        ("ACCESS_CARD", "Access Card / Badge"),
        ("SOFTWARE", "Software License"),
        ("OTHER", "Other"),
    ]
    STATUS_CHOICES = [
        ("AVAILABLE", "Available"),
        ("ASSIGNED", "Assigned"),
        ("MAINTENANCE", "Under Maintenance"),
        ("RETIRED", "Retired / Lost"),
    ]
    CONDITION_CHOICES = [
        ("NEW", "New"),
        ("GOOD", "Good"),
        ("FAIR", "Fair"),
        ("DAMAGED", "Damaged"),
    ]

    asset_tag = models.CharField(max_length=50, unique=True, db_index=True)
    name = models.CharField(max_length=150)
    category = models.CharField(max_length=20, choices=CATEGORIES, default="LAPTOP")
    brand = models.CharField(max_length=100, blank=True, default="")
    model_name = models.CharField(max_length=120, blank=True, default="")
    serial_number = models.CharField(max_length=100, unique=True)
    purchase_date = models.DateField(null=True, blank=True)
    purchase_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    warranty_expiry = models.DateField(null=True, blank=True)
    location = models.ForeignKey(
        "organization.WorkLocation", on_delete=models.SET_NULL, null=True, blank=True
    )
    condition = models.CharField(max_length=20, choices=CONDITION_CHOICES, default="GOOD")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="AVAILABLE", db_index=True)
    specifications = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["asset_tag"]

    def __str__(self):
        return f"{self.asset_tag} - {self.name}"


class AssetAssignment(models.Model):
    STATUS_CHOICES = [
        ("ASSIGNED", "Assigned"),
        ("RETURNED", "Returned"),
    ]

    asset = models.ForeignKey(Asset, on_delete=models.CASCADE, related_name="assignments")
    employee = models.ForeignKey(
        "employees.Employee", on_delete=models.CASCADE, related_name="asset_assignments"
    )
    assigned_date = models.DateField()
    return_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="ASSIGNED", db_index=True)
    condition_on_issue = models.CharField(max_length=20, default="GOOD")
    condition_on_return = models.CharField(max_length=20, blank=True, default="")
    handover_document_url = models.CharField(max_length=500, blank=True, default="")
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="issued_assets"
    )
    returned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="received_assets"
    )
    notes = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-assigned_date", "-created_at"]


class AssetMaintenanceLog(models.Model):
    asset = models.ForeignKey(Asset, on_delete=models.CASCADE, related_name="maintenance_logs")
    maintenance_date = models.DateField()
    issue_description = models.TextField()
    vendor = models.CharField(max_length=150, blank=True, default="")
    cost = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    resolved = models.BooleanField(default=True)
    notes = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-maintenance_date"]
